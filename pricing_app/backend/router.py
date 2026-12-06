"""Pricing app API. Mounted at /api/v1/pricing in core/backend/main.py.

Every route checks access with require_access("pricing", <feature>) and needs a store user.
The store always comes from the logged-in user. Pricing works for the whole store (one price
in all branches), so routes have no branch filter.

Retailyst never changes prices in the POS. Accepted prices are exported as a file that the
store loads into its POS by hand.
"""

import io
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from core.backend.access import store_feature_enabled, user_permissions
from core.backend.audit import audit
from core.backend.datahub.models import Product
from core.backend.deps import DbSession, require_access
from core.backend.models import Role, Store, StoreAppState, User
from pricing_app.backend import views
from pricing_app.backend.elasticity import LOOKBACK_WEEKS, MIN_PRICE_LEVELS, MIN_WEEKS
from pricing_app.backend.margins import (
    DEFAULT_PERIOD_DAYS,
    GST_RATE,
    average_margin,
    category_margins,
    product_margins,
)
from pricing_app.backend.models import (
    ROUNDING_MODES,
    CostChangeAlert,
    PriceRule,
    PriceRuleMaxPrice,
    PriceSuggestion,
    PricingRun,
)
from pricing_app.backend.rules import load_rules
from pricing_app.backend.sales import data_end, weekly_points
from pricing_app.backend.service import (
    RunBusy,
    active_run,
    create_run,
    latest_run,
    run_in_background,
)

router = APIRouter(tags=["pricing"])

APP = "pricing"


def access(feature: str | None = None):
    """Dependency: access check for this feature, and the user must belong to a store."""
    checker = require_access(APP, feature)

    def store_user(user: Annotated[User, Depends(checker)]) -> User:
        if user.store_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Open the app as a store user.")
        return user

    return Annotated[User, Depends(store_user)]


AppUser = access()
MarginUser = access("pricing.margin_view")
CostUser = access("pricing.cost_alerts")
SensitivityUser = access("pricing.price_sensitivity")
SuggestionUser = access("pricing.suggestions")


# ---------- Shapes ----------


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    products_used: int
    suggestions_made: int
    rule_conflicts: int
    error: str | None


class MaxPriceIn(BaseModel):
    product_id: uuid.UUID
    max_price: float = Field(gt=0, le=10_000_000)


class RulesIn(BaseModel):
    min_margin_pct: float = Field(ge=0, lt=100)
    max_change_pct: float = Field(gt=0, le=100)
    rounding: Literal["none", "end_9", "nearest_5", "nearest_10"]
    max_prices: list[MaxPriceIn] = Field(default_factory=list, max_length=5000)


class BulkIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)
    action: Literal["accept", "reject"]


# ---------- Helpers ----------


def _store(db: Session, user: User) -> Store:
    return db.get(Store, user.store_id)


def _approver(db: Session, user: User) -> None:
    if not user_permissions(db, user).can_approve:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You do not have permission to approve prices."
        )


def _rules_out(db: Session, user: User) -> dict:
    store = _store(db, user)
    row = db.get(PriceRule, store.id)
    rules = load_rules(db, store.id)
    max_prices = db.execute(
        select(PriceRuleMaxPrice, Product)
        .join(Product, Product.id == PriceRuleMaxPrice.product_id)
        .where(PriceRuleMaxPrice.store_id == store.id)
        .order_by(Product.name)
    )
    return {
        "min_margin_pct": rules.min_margin_pct,
        "max_change_pct": rules.max_change_pct,
        "rounding": rules.rounding,
        "rounding_options": list(ROUNDING_MODES),
        "max_prices": [
            {
                "product_id": str(p.id),
                "name": p.name,
                "sku": p.sku,
                "max_price": float(m.max_price),
            }
            for m, p in max_prices
        ],
        "tax_mode": store.tax_mode,
        "gst_rate_pct": GST_RATE * 100,
        "currency": store.currency,
        "can_edit": user.role == Role.STORE_ADMIN,
        "updated_at": row.updated_at.isoformat() if row and row.updated_at else None,
    }


# ---------- Runs and summary ----------


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route kept for health checks of the app."""
    return {"app": APP, "status": "ok"}


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
def start_run(user: AppUser, db: DbSession, background: BackgroundTasks) -> RunOut:
    """Start a pricing run in the background. One run at a time per store."""
    try:
        run = create_run(db, _store(db, user))
    except RunBusy as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.commit()
    background.add_task(run_in_background, run.id)
    return RunOut.model_validate(run)


@router.get("/runs")
def list_runs(user: AppUser, db: DbSession) -> list[RunOut]:
    runs = db.scalars(
        select(PricingRun)
        .where(PricingRun.store_id == user.store_id)
        .order_by(PricingRun.started_at.desc())
        .limit(10)
    )
    return [RunOut.model_validate(r) for r in runs]


@router.get("/runs/latest")
def get_latest_run(user: AppUser, db: DbSession) -> RunOut | None:
    run = latest_run(db, user.store_id, done_only=False)
    return RunOut.model_validate(run) if run else None


@router.get("/summary")
def summary(user: AppUser, db: DbSession) -> dict:
    """Cards for the overview page. Numbers of a feature that is off are null."""
    store = _store(db, user)
    on = {
        f: store_feature_enabled(db, store.id, f"pricing.{f}")
        for f in ("margin_view", "cost_alerts", "suggestions")
    }
    rules = load_rules(db, store.id)
    up_to = data_end(db, store)
    running = active_run(db, store.id)
    last = latest_run(db, store.id, done_only=False)
    done = latest_run(db, store.id)
    state = db.get(StoreAppState, (store.id, APP))

    margin = None
    if on["margin_view"] and up_to:
        rows = product_margins(db, store, rules.min_margin_pct, end=up_to)
        value = average_margin(rows)
        margin = {
            "average_margin_pct": round(value, 2) if value is not None else None,
            "products": len(rows),
            "below_min_margin": sum(1 for r in rows if r.status in ("low", "negative")),
            "negative": sum(1 for r in rows if r.status == "negative"),
            "without_cost": sum(1 for r in rows if r.status == "no_cost"),
        }
    open_alerts = None
    if on["cost_alerts"]:
        open_alerts = db.scalar(
            select(func.count())
            .select_from(CostChangeAlert)
            .where(CostChangeAlert.store_id == store.id, CostChangeAlert.resolved_at.is_(None))
        )
    waiting = accepted = None
    if on["suggestions"]:
        counts = dict(
            db.execute(
                select(PriceSuggestion.status, func.count())
                .where(PriceSuggestion.store_id == store.id)
                .group_by(PriceSuggestion.status)
            ).all()
        )
        waiting, accepted = counts.get("new", 0), counts.get("accepted", 0)
    return {
        "data_up_to": up_to.isoformat() if up_to else None,
        "period_days": DEFAULT_PERIOD_DAYS,
        "min_weeks": MIN_WEEKS,
        "min_price_levels": MIN_PRICE_LEVELS,
        "stale": bool(state and state.stale),
        "running": RunOut.model_validate(running) if running else None,
        "last_run": RunOut.model_validate(last) if last else None,
        "latest_done": RunOut.model_validate(done) if done else None,
        "min_margin_pct": rules.min_margin_pct,
        "tax_mode": store.tax_mode,
        "currency": store.currency,
        "margins": margin,
        "open_cost_alerts": open_alerts,
        "suggestions_waiting": waiting,
        "accepted_waiting_export": accepted,
    }


# ---------- Rules ----------


@router.get("/rules")
def get_rules(user: SuggestionUser, db: DbSession) -> dict:
    return _rules_out(db, user)


@router.put("/rules")
def put_rules(body: RulesIn, user: SuggestionUser, db: DbSession) -> dict:
    """Save the rules and the per-product max prices (the list replaces the old one).
    Store Admin only."""
    if user.role != Role.STORE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a Store Admin can change price rules.")
    store_id = user.store_id
    ids = {m.product_id for m in body.max_prices}
    if len(ids) != len(body.max_prices):
        raise HTTPException(422, "Each product can have only one max price.")
    if ids:
        found = set(
            db.scalars(select(Product.id).where(Product.store_id == store_id, Product.id.in_(ids)))
        )
        if found != ids:
            raise HTTPException(422, "One or more products were not found in your store.")
    row = db.get(PriceRule, store_id)
    if row is None:
        row = PriceRule(store_id=store_id)
        db.add(row)
    row.min_margin_pct = Decimal(str(round(body.min_margin_pct, 2)))
    row.max_change_pct = Decimal(str(round(body.max_change_pct, 2)))
    row.rounding = body.rounding
    row.updated_by = user.id
    row.updated_at = datetime.now(UTC)
    db.execute(delete(PriceRuleMaxPrice).where(PriceRuleMaxPrice.store_id == store_id))
    db.add_all(
        PriceRuleMaxPrice(
            store_id=store_id,
            product_id=m.product_id,
            max_price=Decimal(str(round(m.max_price, 2))),
        )
        for m in body.max_prices
    )
    audit(
        db,
        "pricing.rules_update",
        user,
        min_margin_pct=body.min_margin_pct,
        max_change_pct=body.max_change_pct,
        rounding=body.rounding,
        max_prices=len(body.max_prices),
    )
    db.commit()
    return _rules_out(db, user)


# ---------- Margins ----------


@router.get("/margins")
def get_margins(
    user: MarginUser,
    db: DbSession,
    category: str | None = None,
    search: str = Query(default="", max_length=100),
    low_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict:
    """Margin per product over the last 90 days of sales, lowest margin first."""
    store = _store(db, user)
    rules = load_rules(db, store.id)
    rows = product_margins(db, store, rules.min_margin_pct)
    if category:
        rows = [r for r in rows if (r.category or "No category") == category]
    if search.strip():
        text = search.strip().lower()
        rows = [r for r in rows if text in r.name.lower() or text in (r.sku or "").lower()]
    if low_only:
        rows = [r for r in rows if r.status in ("low", "negative")]
    start = (page - 1) * page_size
    return {
        "period_days": DEFAULT_PERIOD_DAYS,
        "tax_mode": store.tax_mode,
        "min_margin_pct": rules.min_margin_pct,
        "total": len(rows),
        "page": page,
        "page_size": page_size,
        "items": [r.as_dict() for r in rows[start : start + page_size]],
    }


@router.get("/margins/categories")
def get_category_margins(user: MarginUser, db: DbSession) -> list[dict]:
    store = _store(db, user)
    rules = load_rules(db, store.id)
    return category_margins(product_margins(db, store, rules.min_margin_pct), rules.min_margin_pct)


# ---------- Cost alerts ----------


@router.get("/cost-alerts")
def get_cost_alerts(user: CostUser, db: DbSession, include_resolved: bool = False) -> list[dict]:
    return views.cost_alerts(db, user.store_id, open_only=not include_resolved)


@router.post("/cost-alerts/{alert_id}/resolve")
def resolve_cost_alert(alert_id: uuid.UUID, user: CostUser, db: DbSession) -> dict:
    alert = db.get(CostChangeAlert, alert_id)
    if alert is None or alert.store_id != user.store_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found.")
    if alert.resolved_at is None:
        alert.resolved_at = datetime.now(UTC)
        alert.resolved_by = user.id
        db.commit()
    return views.alert_dict(alert, db.get(Product, alert.product_id))


# ---------- Price sensitivity ----------


@router.get("/elasticity")
def get_elasticity(
    user: SensitivityUser, db: DbSession, product_id: uuid.UUID | None = None
) -> dict:
    """Without product_id: the saved elasticity of every product in the latest run.
    With product_id: the weekly price and units sold (52 weeks) and the product's elasticity."""
    store = _store(db, user)
    run = latest_run(db, store.id)
    if product_id is None:
        if run is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No pricing run yet.")
        return {"run_id": str(run.id), "items": views.elasticity_list(db, store.id, run.id)}
    product = db.get(Product, product_id)
    if product is None or product.store_id != store.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found.")
    end = data_end(db, store)
    points = weekly_points(db, store, end, LOOKBACK_WEEKS, [product_id]) if end else {}
    return {
        "product": {
            "id": str(product.id),
            "name": product.name,
            "sku": product.sku,
            "category": product.category,
        },
        "points": [
            {
                "week_start": p.week_start.isoformat(),
                "price": round(p.price, 2),
                "qty": round(p.qty, 3),
                "promo": p.promo,
            }
            for p in points.get(str(product_id), [])
        ],
        "elasticity": views.elasticity_for(db, run.id if run else None, product_id),
        "min_weeks": MIN_WEEKS,
        "min_price_levels": MIN_PRICE_LEVELS,
    }


# ---------- Suggestions ----------


SuggestionStatus = Literal["new", "accepted", "rejected", "exported", "all"]


@router.get("/suggestions")
def get_suggestions(
    user: SuggestionUser,
    db: DbSession,
    status_filter: Annotated[SuggestionStatus, Query(alias="status")] = "new",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict:
    statuses = None if status_filter == "all" else (status_filter,)
    total, items = views.suggestions(db, user.store_id, statuses, page, page_size)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "can_approve": user_permissions(db, user).can_approve,
        "items": items,
    }


def _decide(db: Session, user: User, ids: list[uuid.UUID], action: str) -> int:
    """Accept or reject suggestions of the user's store. Exported ones cannot change."""
    new_status = "accepted" if action == "accept" else "rejected"
    result = db.execute(
        update(PriceSuggestion)
        .where(
            PriceSuggestion.store_id == user.store_id,
            PriceSuggestion.id.in_(ids),
            PriceSuggestion.status.in_(("new", "accepted", "rejected")),
        )
        .values(status=new_status, decided_by=user.id, decided_at=datetime.now(UTC))
    )
    return result.rowcount or 0


def _one(db: Session, user: User, suggestion_id: uuid.UUID, action: str) -> dict:
    _approver(db, user)
    s = db.get(PriceSuggestion, suggestion_id)
    if s is None or s.store_id != user.store_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suggestion not found.")
    if s.status == "exported":
        raise HTTPException(status.HTTP_409_CONFLICT, "This price was already exported.")
    _decide(db, user, [suggestion_id], action)
    db.commit()
    db.refresh(s)
    return views.suggestion_dict(s, db.get(Product, s.product_id))


@router.post("/suggestions/{suggestion_id}/accept")
def accept_suggestion(suggestion_id: uuid.UUID, user: SuggestionUser, db: DbSession) -> dict:
    return _one(db, user, suggestion_id, "accept")


@router.post("/suggestions/{suggestion_id}/reject")
def reject_suggestion(suggestion_id: uuid.UUID, user: SuggestionUser, db: DbSession) -> dict:
    return _one(db, user, suggestion_id, "reject")


@router.post("/suggestions/bulk")
def bulk_decide(body: BulkIn, user: SuggestionUser, db: DbSession) -> dict:
    _approver(db, user)
    changed = _decide(db, user, body.ids, body.action)
    db.commit()
    return {"changed": changed, "skipped": len(set(body.ids)) - changed}


def _export_frame(db: Session, user: User, include_exported: bool) -> pd.DataFrame:
    """Accepted prices for the POS, and mark them 'exported'."""
    _approver(db, user)
    statuses = ("accepted", "exported") if include_exported else ("accepted",)
    rows = list(
        db.execute(
            select(PriceSuggestion, Product)
            .join(Product, Product.id == PriceSuggestion.product_id)
            .where(
                PriceSuggestion.store_id == user.store_id,
                Product.store_id == user.store_id,
                PriceSuggestion.status.in_(statuses),
            )
            .order_by(Product.name, PriceSuggestion.decided_at.desc())
        )
    )
    seen, records, ids = set(), [], []
    for s, p in rows:
        if p.id in seen:  # only the latest decision per product
            continue
        seen.add(p.id)
        ids.append(s.id)
        records.append(
            {
                "SKU": p.sku or "",
                "Product": p.name,
                "Old price": float(s.current_price),
                "New price": float(s.suggested_price),
            }
        )
    if ids:
        db.execute(
            update(PriceSuggestion)
            .where(PriceSuggestion.id.in_(ids), PriceSuggestion.status == "accepted")
            .values(status="exported")
        )
    audit(db, "pricing.export", user, prices=len(records))
    db.commit()
    return pd.DataFrame(records, columns=["SKU", "Product", "Old price", "New price"])


def _file_name(kind: str) -> str:
    return f"new-prices-{date.today().isoformat()}.{kind}"


@router.get("/suggestions/export.csv")
def export_csv(user: SuggestionUser, db: DbSession, include_exported: bool = False) -> Response:
    out = io.StringIO()
    _export_frame(db, user, include_exported).to_csv(out, index=False)
    return Response(
        "﻿" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_file_name("csv")}"'},
    )


@router.get("/suggestions/export.xlsx")
def export_xlsx(user: SuggestionUser, db: DbSession, include_exported: bool = False) -> Response:
    out = io.BytesIO()
    _export_frame(db, user, include_exported).to_excel(out, index=False, sheet_name="New prices")
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{_file_name("xlsx")}"'},
    )


# ---------- Products ----------


@router.get("/products")
def search_products(
    user: AppUser, db: DbSession, search: str = Query(default="", max_length=100)
) -> list[dict]:
    """Product search (price-vs-sales chart and per-product max prices)."""
    query = select(
        Product.id, Product.name, Product.sku, Product.category, Product.cost_price
    ).where(
        Product.store_id == user.store_id,
        Product.is_active.is_(True),
        Product.merged_into_id.is_(None),
    )
    if search.strip():
        like = f"%{search.strip()}%"
        query = query.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    rows = db.execute(query.order_by(func.lower(Product.name)).limit(20))
    return [
        {
            "id": str(i),
            "name": n,
            "sku": s,
            "category": c,
            "cost_price": float(cost) if cost is not None else None,
        }
        for i, n, s, c, cost in rows
    ]
