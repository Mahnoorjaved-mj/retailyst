"""Assortment app API. Mounted at /api/v1/assortment in core/backend/main.py.

Every route checks access with require_access("assortment", <feature>, "branch_id").
The store always comes from the logged-in user.
"""

import csv
import io
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from assortment_app.backend import recommend
from assortment_app.backend.baskets import data_end
from assortment_app.backend.models import AssocRun
from assortment_app.backend.rules import MIN_BILLS, MODES, Thresholds
from assortment_app.backend.service import (
    RunBusy,
    active_run,
    create_run,
    latest_run,
    run_in_background,
)
from core.backend.access import user_branch_ids
from core.backend.datahub.models import Product
from core.backend.deps import DbSession, require_access
from core.backend.models import Branch, Store, StoreAppState, User

router = APIRouter(tags=["assortment"])

APP = "assortment"
BranchId = Annotated[uuid.UUID | None, Query(description="Empty = all branches")]


def access(feature: str | None = None):
    """Dependency: access check for this feature, and the user must belong to a store."""
    checker = require_access(APP, feature, "branch_id")

    def store_user(user: Annotated[User, Depends(checker)]) -> User:
        if user.store_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Open the app as a store user.")
        return user

    return Annotated[User, Depends(store_user)]


AppUser = access()
RulesUser = access("assortment.bought_together")
RecoUser = access("assortment.recommendations")
BundleUser = access("assortment.bundles")
ShelfUser = access("assortment.shelf_suggestions")
BranchUser = access("assortment.branch_comparison")
SeasonUser = access("assortment.seasonal_view")


# ---------- Shapes ----------


class RunIn(BaseModel):
    period: Literal["30d", "90d", "365d", "custom"] = "90d"
    start: date | None = None
    end: date | None = None
    branch_id: uuid.UUID | None = None
    mode: Literal["strong", "medium", "all", "expert"] = "all"
    min_support: float | None = Field(default=None, gt=0, le=1)
    min_confidence: float | None = Field(default=None, gt=0, le=1)
    min_lift: float | None = Field(default=None, ge=0)


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    branch_id: uuid.UUID | None
    period_start: date
    period_end: date
    mode: str
    min_support: float
    min_confidence: float
    min_lift: float
    bills_used: int
    items_used: int
    rules_found: int
    trigger: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    seconds: float | None
    error: str | None


# ---------- Helpers ----------


def _store(db: Session, user: User) -> Store:
    return db.get(Store, user.store_id)


def _done_run(db: Session, user: User, branch_id: uuid.UUID | None) -> AssocRun:
    run = latest_run(db, user.store_id, branch_id)
    if run is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "No analysis yet. Click 'Run analysis now' first."
        )
    return run


# ---------- Runs and summary ----------


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route kept for health checks of the app."""
    return {"app": APP, "status": "ok"}


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
def start_run(body: RunIn, user: AppUser, db: DbSession, background: BackgroundTasks) -> RunOut:
    """Start an analysis in the background. One run at a time per store."""
    if body.branch_id and body.branch_id not in user_branch_ids(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this branch.")
    thresholds = None
    if body.mode == "expert":
        if None in (body.min_support, body.min_confidence, body.min_lift):
            raise HTTPException(422, "Expert mode needs min_support, min_confidence and min_lift.")
        thresholds = Thresholds(body.min_support, body.min_confidence, body.min_lift)
    try:
        run = create_run(
            db,
            _store(db, user),
            branch_id=body.branch_id,
            period=body.period,
            start=body.start,
            end=body.end,
            mode=body.mode,
            thresholds=thresholds,
        )
    except RunBusy as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    background.add_task(run_in_background, run.id)
    return RunOut.model_validate(run)


@router.get("/runs")
def list_runs(user: AppUser, db: DbSession, branch_id: BranchId = None) -> list[RunOut]:
    scope = AssocRun.branch_id.is_(None) if branch_id is None else AssocRun.branch_id == branch_id
    runs = db.scalars(
        select(AssocRun)
        .where(AssocRun.store_id == user.store_id, scope)
        .order_by(AssocRun.started_at.desc())
        .limit(10)
    )
    return [RunOut.model_validate(r) for r in runs]


@router.get("/runs/latest")
def get_latest_run(user: AppUser, db: DbSession, branch_id: BranchId = None) -> RunOut | None:
    run = latest_run(db, user.store_id, branch_id, done_only=False)
    return RunOut.model_validate(run) if run else None


@router.get("/summary")
def summary(user: AppUser, db: DbSession, branch_id: BranchId = None) -> dict:
    """Cards for the overview page."""
    store = _store(db, user)
    done = latest_run(db, store.id, branch_id)
    last = latest_run(db, store.id, branch_id, done_only=False)
    state = db.get(StoreAppState, (store.id, APP))
    top = []
    if done:
        filters = recommend.RuleFilter(mode="medium", page_size=20)
        rows = recommend.list_rules(db, done, filters)[1]
        top = [r for r in rows if len(r["antecedent"]) == 1 and len(r["consequent"]) == 1][:5]
    up_to = data_end(db, store)
    running = active_run(db, store.id)
    return {
        "min_bills": MIN_BILLS,
        "data_up_to": up_to.isoformat() if up_to else None,
        "stale": bool(state and state.stale),
        "running": RunOut.model_validate(running) if running else None,
        "last_run": RunOut.model_validate(last) if last else None,
        "latest_done": RunOut.model_validate(done) if done else None,
        "strong_pairs": (
            recommend.list_rules(db, done, recommend.RuleFilter(mode="strong", page_size=1))[0]
            if done
            else 0
        ),
        "top_pairs": top,
    }


# ---------- Rules ----------


def _rule_filter(
    mode: Literal["strong", "medium", "all"] | None = None,
    product_id: str | None = None,
    category: str | None = None,
    min_lift: float | None = None,
    sort: Literal["lift", "confidence", "support"] = "lift",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> recommend.RuleFilter:
    return recommend.RuleFilter(mode, product_id, category, min_lift, sort, page, page_size)


RuleFilterDep = Annotated[recommend.RuleFilter, Depends(_rule_filter)]


@router.get("/rules")
def get_rules(
    user: RulesUser, db: DbSession, filters: RuleFilterDep, branch_id: BranchId = None
) -> dict:
    run = _done_run(db, user, branch_id)
    total, items = recommend.list_rules(db, run, filters)
    return {
        "run_id": str(run.id),
        "total": total,
        "page": filters.page,
        "page_size": filters.page_size,
        "modes": {k: v.__dict__ for k, v in MODES.items()},
        "items": items,
    }


def _export_rows(db: Session, user: User, filters, branch_id) -> pd.DataFrame:
    run = _done_run(db, user, branch_id)
    filters.page, filters.page_size = 1, 5_000
    items = recommend.list_rules(db, run, filters)[1]
    return pd.DataFrame(
        [
            {
                "If bought": recommend.names(r["antecedent"]),
                "Also bought": recommend.names(r["consequent"]),
                "Support %": round(r["support"] * 100, 2),
                "Confidence %": round(r["confidence"] * 100, 1),
                "Lift": round(r["lift"], 2),
                "Bills": r["bills_count"],
                "Meaning": r["text"],
            }
            for r in items
        ]
    )


@router.get("/rules/export.csv")
def export_csv(
    user: RulesUser, db: DbSession, filters: RuleFilterDep, branch_id: BranchId = None
) -> Response:
    out = io.StringIO()
    _export_rows(db, user, filters, branch_id).to_csv(out, index=False, quoting=csv.QUOTE_MINIMAL)
    return Response(
        "﻿" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="bought-together.csv"'},
    )


@router.get("/rules/export.xlsx")
def export_xlsx(
    user: RulesUser, db: DbSession, filters: RuleFilterDep, branch_id: BranchId = None
) -> Response:
    out = io.BytesIO()
    _export_rows(db, user, filters, branch_id).to_excel(out, index=False, sheet_name="Rules")
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="bought-together.xlsx"'},
    )


# ---------- Recommendations, bundles, shelf ----------


@router.get("/products")
def search_products(
    user: RecoUser, db: DbSession, search: str = Query(default="", max_length=100)
) -> list[dict]:
    """Product search for the recommendations page."""
    query = select(Product.id, Product.name, Product.sku, Product.category).where(
        Product.store_id == user.store_id, Product.is_active.is_(True)
    )
    if search.strip():
        like = f"%{search.strip()}%"
        query = query.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    rows = db.execute(query.order_by(func.lower(Product.name)).limit(20))
    return [{"id": str(i), "name": n, "sku": s, "category": c} for i, n, s, c in rows]


@router.get("/recommendations")
def get_recommendations(
    user: RecoUser, db: DbSession, product_id: uuid.UUID, branch_id: BranchId = None
) -> dict:
    run = _done_run(db, user, branch_id)
    product = recommend.products(db, user.store_id, [str(product_id)]).get(str(product_id))
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found.")
    return {"product": product, "items": recommend.recommendations(db, run, str(product_id))}


@router.get("/bundles")
def get_bundles(user: BundleUser, db: DbSession, branch_id: BranchId = None) -> list[dict]:
    return recommend.bundles(db, _done_run(db, user, branch_id))


@router.get("/shelf-suggestions")
def get_shelf(user: ShelfUser, db: DbSession, branch_id: BranchId = None) -> list[dict]:
    return recommend.shelf_suggestions(db, _done_run(db, user, branch_id))


# ---------- Branch comparison and seasonal ----------


@router.get("/branch-comparison")
def get_branch_comparison(
    user: BranchUser,
    db: DbSession,
    pair: str | None = Query(default=None, description="Two product IDs: A,B. Empty = top pair"),
) -> dict:
    run = _done_run(db, user, None)
    if pair:
        try:
            a, b = (str(uuid.UUID(p.strip())) for p in pair.split(","))
        except ValueError as exc:
            raise HTTPException(422, "pair must be two product IDs separated by a comma.") from exc
    else:
        pairs = recommend.top_pairs(db, run, 1)
        if not pairs:
            return {"product_a": None, "product_b": None, "branches": [], "pairs": []}
        a, b = pairs[0]
    result = recommend.branch_comparison(db, _store(db, user), run, a, b, user_branch_ids(db, user))
    pairs = recommend.top_pairs(db, run, 10)
    result["pairs"] = [
        {"key": f"{x},{y}", **{"a": i.get(x), "b": i.get(y)}}
        for x, y in pairs
        for i in [recommend.products(db, user.store_id, [x, y])]
    ]
    return result


@router.get("/seasonal")
def get_seasonal(user: SeasonUser, db: DbSession, branch_id: BranchId = None) -> dict:
    return recommend.seasonal(db, _store(db, user), _done_run(db, user, branch_id))


@router.get("/branches")
def my_branches(user: AppUser, db: DbSession) -> list[dict]:
    """Branches this user may pick in the app's filters."""
    allowed = user_branch_ids(db, user)
    rows = db.execute(
        select(Branch.id, Branch.code, Branch.name)
        .where(Branch.store_id == user.store_id)
        .order_by(Branch.code)
    )
    return [{"id": str(i), "code": c, "name": n} for i, c, n in rows if i in allowed]
