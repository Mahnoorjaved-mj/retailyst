"""Stock app API. Mounted at /api/v1/stock in core/backend/main.py.

Every route checks access with require_access("stock", <feature>, "branch_id").
The store always comes from the logged-in user. Without a branch_id, lists show the
branches the user may see (all branches for a Store Admin).
"""

import csv
import io
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from core.backend.access import user_branch_ids
from core.backend.datahub.models import Product, StockLevel
from core.backend.deps import DbSession, require_access
from core.backend.models import Branch, Role, Store, StoreAppState, User
from stock_app.backend import results
from stock_app.backend.alerts import DEAD_STOCK_DAYS
from stock_app.backend.models import ForecastRun, OrderSetting
from stock_app.backend.reorder import DEFAULT_DELIVERY_DAYS, DEFAULT_SAFETY_DAYS
from stock_app.backend.select import HORIZON_DAYS, LOW_CONFIDENCE_DAYS, MIN_STORE_DAYS
from stock_app.backend.series import data_end
from stock_app.backend.service import (
    RunBusy,
    active_run,
    create_run,
    latest_run,
    run_in_background,
)

router = APIRouter(tags=["stock"])

APP = "stock"
BranchId = Annotated[uuid.UUID | None, Query(description="Empty = all your branches")]


def access(feature: str | None = None):
    """Dependency: access check for this feature, and the user must belong to a store."""
    checker = require_access(APP, feature, "branch_id")

    def store_user(user: Annotated[User, Depends(checker)]) -> User:
        if user.store_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Open the app as a store user.")
        return user

    return Annotated[User, Depends(store_user)]


AppUser = access()
ForecastUser = access("stock.forecast")
ReorderUser = access("stock.reorder_list")
AlertUser = access("stock.stockout_alerts")
DeadUser = access("stock.dead_stock")
VelocityUser = access("stock.velocity")


# ---------- Shapes ----------


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model: str
    horizon_days: int
    status: str
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    metrics: dict
    error: str | None


class SettingIn(BaseModel):
    level: Literal["store", "category", "product"]
    category: str | None = Field(default=None, max_length=150)
    product_id: uuid.UUID | None = None
    delivery_days: int = Field(ge=0, le=365)
    safety_days: float | None = Field(default=None, ge=0, le=365)
    safety_qty: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_level(self) -> "SettingIn":
        if self.level == "category" and not self.category:
            raise ValueError("A category setting needs a category.")
        if self.level == "product" and not self.product_id:
            raise ValueError("A product setting needs a product.")
        return self


class SettingsIn(BaseModel):
    delivery_days: int = Field(ge=0, le=365)
    safety_days: float = Field(ge=0, le=365)
    rules: list[SettingIn] = Field(default_factory=list, max_length=2000)


# ---------- Helpers ----------


def _store(db: Session, user: User) -> Store:
    return db.get(Store, user.store_id)


def _branches(db: Session, user: User, branch_id: uuid.UUID | None) -> set[uuid.UUID]:
    """The branch asked for (access already checked), or every branch the user may see."""
    return {branch_id} if branch_id else user_branch_ids(db, user)


def _done_run(db: Session, user: User) -> ForecastRun:
    run = latest_run(db, user.store_id)
    if run is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "No forecast yet. Click 'Run forecast now' first."
        )
    return run


def _decimal(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


def _run_out(run: ForecastRun | None) -> RunOut | None:
    return RunOut.model_validate(run) if run else None


# ---------- Runs and summary ----------


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route kept for health checks of the app."""
    return {"app": APP, "status": "ok"}


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
def start_run(user: AppUser, db: DbSession, background: BackgroundTasks) -> RunOut:
    """Start a forecast in the background. One run at a time per store."""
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
        select(ForecastRun)
        .where(ForecastRun.store_id == user.store_id)
        .order_by(ForecastRun.started_at.desc())
        .limit(10)
    )
    return [RunOut.model_validate(r) for r in runs]


@router.get("/runs/latest")
def get_latest_run(user: AppUser, db: DbSession) -> RunOut | None:
    return _run_out(latest_run(db, user.store_id, done_only=False))


@router.get("/summary")
def summary(user: AppUser, db: DbSession, branch_id: BranchId = None) -> dict:
    """Cards for the overview page."""
    store = _store(db, user)
    branches = _branches(db, user, branch_id)
    done = latest_run(db, store.id)
    state = db.get(StoreAppState, (store.id, APP))
    has_stock = db.scalar(select(StockLevel.id).where(StockLevel.store_id == store.id).limit(1))
    to_reorder = running_out = 0
    dead_value = 0.0
    dead_items = 0
    if done:
        to_reorder = results.reorder_list(db, store.id, branches, page_size=1)[0]
        running_out = len(results.open_alerts(db, store.id, branches, "stock_out_soon"))
        dead = results.open_alerts(db, store.id, branches, "dead_stock")
        dead_items, dead_value = len(dead), results.dead_stock_value(dead)
    up_to = data_end(db, store)
    running = active_run(db, store.id)
    metrics = done.metrics if done else {}
    return {
        "data_up_to": up_to.isoformat() if up_to else None,
        "has_stock": bool(has_stock),
        "stale": bool(state and state.stale),
        "min_days": MIN_STORE_DAYS,
        "running": _run_out(running),
        "last_run": _run_out(latest_run(db, store.id, done_only=False)),
        "latest_done": _run_out(done),
        "items_to_reorder": to_reorder,
        "running_out_soon": running_out,
        "dead_stock_items": dead_items,
        "dead_stock_value": dead_value,
        "currency": store.currency,
        "forecast_wape": metrics.get("wape"),
        "forecast_from": metrics.get("forecast_from"),
    }


# ---------- Order settings ----------


def _settings_out(db: Session, store_id: uuid.UUID, user: User) -> dict:
    rows = db.scalars(select(OrderSetting).where(OrderSetting.store_id == store_id)).all()
    store_row = next((r for r in rows if r.level == "store"), None)
    names = results.product_info(db, store_id, [r.product_id for r in rows if r.product_id])
    rules = [
        {
            "id": str(r.id),
            "level": r.level,
            "category": r.category,
            "product": names.get(str(r.product_id)) if r.product_id else None,
            "delivery_days": r.delivery_days,
            "safety_days": float(r.safety_days) if r.safety_days is not None else None,
            "safety_qty": float(r.safety_qty) if r.safety_qty is not None else None,
        }
        for r in rows
        if r.level != "store"
    ]
    rules.sort(
        key=lambda r: (r["level"], r["category"] or "", (r["product"] or {}).get("name") or "")
    )
    return {
        "delivery_days": store_row.delivery_days if store_row else DEFAULT_DELIVERY_DAYS,
        "safety_days": (
            float(store_row.safety_days)
            if store_row and store_row.safety_days is not None
            else DEFAULT_SAFETY_DAYS
        ),
        "is_default": store_row is None,
        "can_edit": user.role == Role.STORE_ADMIN,
        "rules": rules,
        "categories": results.categories(db, store_id),
        "dead_stock_days": DEAD_STOCK_DAYS,
        "horizon_days": HORIZON_DAYS,
        "low_confidence_days": LOW_CONFIDENCE_DAYS,
    }


@router.get("/order-settings")
def get_order_settings(user: AppUser, db: DbSession) -> dict:
    return _settings_out(db, user.store_id, user)


@router.put("/order-settings")
def put_order_settings(body: SettingsIn, user: AppUser, db: DbSession) -> dict:
    """Replace the store's order settings. Store Admin only. Used from the next run."""
    if user.role != Role.STORE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a Store Admin can change this.")
    product_ids = {r.product_id for r in body.rules if r.level == "product"}
    if product_ids:
        found = set(
            db.scalars(
                select(Product.id).where(
                    Product.store_id == user.store_id, Product.id.in_(product_ids)
                )
            )
        )
        if product_ids - found:
            raise HTTPException(422, "A product in the settings was not found.")
    keys = [(r.level, r.category if r.level == "category" else r.product_id) for r in body.rules]
    if len(keys) != len(set(keys)):
        raise HTTPException(422, "Each category or product can have only one setting.")

    db.execute(delete(OrderSetting).where(OrderSetting.store_id == user.store_id))
    rows = [
        OrderSetting(
            store_id=user.store_id,
            level="store",
            delivery_days=body.delivery_days,
            safety_days=Decimal(str(body.safety_days)),
            updated_by=user.id,
        )
    ]
    for rule in body.rules:
        if rule.level == "store":
            continue
        rows.append(
            OrderSetting(
                store_id=user.store_id,
                level=rule.level,
                category=rule.category if rule.level == "category" else None,
                product_id=rule.product_id if rule.level == "product" else None,
                delivery_days=rule.delivery_days,
                safety_days=_decimal(rule.safety_days),
                safety_qty=_decimal(rule.safety_qty),
                updated_by=user.id,
            )
        )
    db.add_all(rows)
    db.commit()
    return _settings_out(db, user.store_id, user)


# ---------- Forecast ----------


@router.get("/products")
def search_products(
    user: ForecastUser, db: DbSession, search: str = Query(default="", max_length=100)
) -> list[dict]:
    """Product search for the forecast page and the order settings."""
    query = select(Product.id, Product.name, Product.sku, Product.category).where(
        Product.store_id == user.store_id, Product.is_active.is_(True)
    )
    if search.strip():
        like = f"%{search.strip()}%"
        query = query.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    rows = db.execute(query.order_by(func.lower(Product.name)).limit(20))
    return [{"id": str(i), "name": n, "sku": s, "category": c} for i, n, s, c in rows]


@router.get("/forecast")
def get_forecast(
    user: ForecastUser,
    db: DbSession,
    product_id: uuid.UUID,
    branch_id: BranchId = None,
    days: int = Query(default=30, ge=1, le=30),
) -> dict:
    """Last 8 weeks of sales and the forecast with its low-high band."""
    run = _done_run(db, user)
    store = _store(db, user)
    out = results.product_forecast(db, store, run, product_id, _branches(db, user, branch_id), days)
    if out["product"] is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found.")
    return out


# ---------- Reorder list ----------


@router.get("/reorder-list")
def get_reorder_list(
    user: ReorderUser,
    db: DbSession,
    branch_id: BranchId = None,
    category: str | None = Query(default=None, max_length=150),
    search: str | None = Query(default=None, max_length=100),
    show_all: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict:
    run = _done_run(db, user)
    total, items = results.reorder_list(
        db,
        user.store_id,
        _branches(db, user, branch_id),
        category,
        search,
        not show_all,
        page,
        page_size,
    )
    return {
        "run_id": str(run.id),
        "total": total,
        "page": page,
        "page_size": page_size,
        "categories": results.categories(db, user.store_id),
        "items": items,
    }


def _export_rows(db, user, branch_id, category, search, show_all) -> pd.DataFrame:
    _done_run(db, user)
    items = results.reorder_list(
        db,
        user.store_id,
        _branches(db, user, branch_id),
        category,
        search,
        not show_all,
        1,
        20_000,
    )[1]
    return pd.DataFrame(
        [
            {
                "Product": (i["product"] or {}).get("name"),
                "SKU": (i["product"] or {}).get("sku"),
                "Category": (i["product"] or {}).get("category"),
                "Branch": (i["branch"] or {}).get("name"),
                "Stock on hand": round(i["stock_on_hand"], 2),
                "Average daily forecast": round(i["daily_forecast"], 2),
                "Days of cover": i["days_of_cover"],
                "Delivery days": i["delivery_days"],
                "Forecast during delivery": round(i["forecast_during_delivery"], 2),
                "Safety stock": round(i["safety_stock"], 2),
                "Reorder qty": i["reorder_qty"],
                "Reason": i["reason"],
            }
            for i in items
        ],
        columns=[
            "Product",
            "SKU",
            "Category",
            "Branch",
            "Stock on hand",
            "Average daily forecast",
            "Days of cover",
            "Delivery days",
            "Forecast during delivery",
            "Safety stock",
            "Reorder qty",
            "Reason",
        ],
    )


@router.get("/reorder-list/export.csv")
def export_csv(
    user: ReorderUser,
    db: DbSession,
    branch_id: BranchId = None,
    category: str | None = Query(default=None, max_length=150),
    search: str | None = Query(default=None, max_length=100),
    show_all: bool = False,
) -> Response:
    out = io.StringIO()
    frame = _export_rows(db, user, branch_id, category, search, show_all)
    frame.to_csv(out, index=False, quoting=csv.QUOTE_MINIMAL)
    return Response(
        "﻿" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="reorder-list.csv"'},
    )


@router.get("/reorder-list/export.xlsx")
def export_xlsx(
    user: ReorderUser,
    db: DbSession,
    branch_id: BranchId = None,
    category: str | None = Query(default=None, max_length=150),
    search: str | None = Query(default=None, max_length=100),
    show_all: bool = False,
) -> Response:
    out = io.BytesIO()
    frame = _export_rows(db, user, branch_id, category, search, show_all)
    frame.to_excel(out, index=False, sheet_name="Reorder list")
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="reorder-list.xlsx"'},
    )


# ---------- Alerts, dead stock, velocity ----------


@router.get("/alerts")
def get_alerts(user: AlertUser, db: DbSession, branch_id: BranchId = None) -> list[dict]:
    """Products that will run out before the next delivery arrives."""
    _done_run(db, user)
    return results.open_alerts(db, user.store_id, _branches(db, user, branch_id), "stock_out_soon")


@router.get("/dead-stock")
def get_dead_stock(user: DeadUser, db: DbSession, branch_id: BranchId = None) -> dict:
    """Products with stock and no sales for 60 days, with the money stuck in them."""
    _done_run(db, user)
    items = results.open_alerts(db, user.store_id, _branches(db, user, branch_id), "dead_stock")
    return {
        "days": DEAD_STOCK_DAYS,
        "currency": _store(db, user).currency,
        "total_value": results.dead_stock_value(items),
        "items": items,
    }


@router.get("/velocity")
def get_velocity(user: VelocityUser, db: DbSession, branch_id: BranchId = None) -> dict:
    """Fast and slow items by units sold per day in the last 28 days."""
    items = results.velocity(db, _store(db, user), _branches(db, user, branch_id))
    counts = {c: sum(1 for i in items if i["class"] == c) for c in ("fast", "middle", "slow")}
    return {"days": results.VELOCITY_DAYS, "counts": counts, "items": items}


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
