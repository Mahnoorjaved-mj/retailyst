"""Read the saved Stock results for the API and the AI Assistant tools.

Every function takes the store ID and the branch IDs the user may see, so one store never
sees another store's rows and staff only see their branches.
"""

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Date, case, cast, func, or_, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Branch, Store
from stock_app.backend.models import Forecast, ForecastRun, ReorderItem, StockAlert
from stock_app.backend.reorder import velocity_classes
from stock_app.backend.series import data_end

HISTORY_WEEKS = 8
VELOCITY_DAYS = 28


def product_info(db: Session, store_id: uuid.UUID, ids) -> dict[str, dict]:
    ids = {uuid.UUID(str(i)) for i in ids}
    if not ids:
        return {}
    rows = db.execute(
        select(Product.id, Product.name, Product.sku, Product.category, Product.cost_price).where(
            Product.store_id == store_id, Product.id.in_(ids)
        )
    )
    return {
        str(i): {
            "id": str(i),
            "name": n,
            "sku": s,
            "category": c,
            "cost_price": float(cost) if cost is not None else None,
        }
        for i, n, s, c, cost in rows
    }


def branch_info(db: Session, store_id: uuid.UUID) -> dict[str, dict]:
    rows = db.execute(
        select(Branch.id, Branch.code, Branch.name).where(Branch.store_id == store_id)
    )
    return {str(i): {"id": str(i), "code": c, "name": n} for i, c, n in rows}


def _product_filter(query, column, category: str | None, search: str | None):
    if category or search:
        query = query.join(Product, Product.id == column)
        if category:
            query = query.where(Product.category == category)
        if search:
            like = f"%{search.strip()}%"
            query = query.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    return query


# ---------- Reorder list ----------


def reorder_list(
    db: Session,
    store_id: uuid.UUID,
    branch_ids: set[uuid.UUID],
    category: str | None = None,
    search: str | None = None,
    only_needed: bool = True,
    page: int = 1,
    page_size: int = 50,
) -> tuple[int, list[dict]]:
    query = select(ReorderItem).where(
        ReorderItem.store_id == store_id, ReorderItem.branch_id.in_(branch_ids)
    )
    if only_needed:
        query = query.where(ReorderItem.reorder_qty > 0)
    query = _product_filter(query, ReorderItem.product_id, category, search)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    cover_first = case((ReorderItem.days_of_cover.is_(None), 1), else_=0)
    items = db.scalars(
        query.order_by(cover_first, ReorderItem.days_of_cover, ReorderItem.reorder_qty.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    products = product_info(db, store_id, [i.product_id for i in items])
    branches = branch_info(db, store_id)
    return total, [
        {
            "product": products.get(str(i.product_id)),
            "branch": branches.get(str(i.branch_id)),
            "stock_on_hand": i.stock_on_hand,
            "daily_forecast": i.daily_forecast,
            "delivery_days": i.delivery_days,
            "forecast_during_delivery": i.forecast_during_delivery,
            "safety_stock": i.safety_stock,
            "reorder_qty": i.reorder_qty,
            "days_of_cover": i.days_of_cover,
            "reason": i.reason,
        }
        for i in items
    ]


def categories(db: Session, store_id: uuid.UUID) -> list[str]:
    rows = db.scalars(
        select(Product.category)
        .where(Product.store_id == store_id, Product.category.is_not(None))
        .distinct()
        .order_by(Product.category)
    )
    return [c for c in rows if c]


# ---------- Alerts and dead stock ----------


def open_alerts(
    db: Session,
    store_id: uuid.UUID,
    branch_ids: set[uuid.UUID],
    kind: str,
    limit: int | None = None,
) -> list[dict]:
    query = select(StockAlert).where(
        StockAlert.store_id == store_id,
        StockAlert.branch_id.in_(branch_ids),
        StockAlert.kind == kind,
        StockAlert.resolved_at.is_(None),
    )
    alerts = db.scalars(query).all()
    products = product_info(db, store_id, [a.product_id for a in alerts])
    branches = branch_info(db, store_id)
    rows = [
        {
            "id": str(a.id),
            "kind": a.kind,
            "product": products.get(str(a.product_id)),
            "branch": branches.get(str(a.branch_id)),
            "created_at": a.created_at.isoformat() if a.created_at else None,
            **a.details,
        }
        for a in alerts
    ]
    if kind == "stock_out_soon":
        rows.sort(key=lambda r: (r.get("days_of_cover") or 0, -(r.get("daily_forecast") or 0)))
    else:
        rows.sort(key=lambda r: -(r.get("money_stuck") or 0))
    return rows[:limit] if limit else rows


def dead_stock_value(rows: list[dict]) -> float:
    return round(sum(r.get("money_stuck") or 0 for r in rows), 2)


# ---------- Forecast ----------


def history(
    db: Session,
    store: Store,
    product_id: uuid.UUID,
    branch_ids: set[uuid.UUID],
    end: date,
    days: int,
) -> dict[date, float]:
    """Net units sold per day (refunds subtract), for the days up to `end`."""
    zone = ZoneInfo(store.timezone)
    start = end - timedelta(days=days - 1)
    day = cast(func.timezone(store.timezone, Bill.sold_at), Date)
    rows = db.execute(
        select(day, func.sum(BillLine.qty))
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(
            Bill.store_id == store.id,
            BillLine.store_id == store.id,
            BillLine.product_id == product_id,
            Bill.branch_id.in_(branch_ids),
            Bill.sold_at >= datetime.combine(start, time.min, zone),
            Bill.sold_at < datetime.combine(end + timedelta(days=1), time.min, zone),
        )
        .group_by(day)
    )
    return {d: max(0.0, float(q)) for d, q in rows}


def product_forecast(
    db: Session,
    store: Store,
    run: ForecastRun | None,
    product_id: uuid.UUID,
    branch_ids: set[uuid.UUID],
    days: int = 30,
) -> dict:
    """Past 8 weeks and the forecast (summed over the branches) with each branch's model."""
    end = data_end(db, store)
    past_days = HISTORY_WEEKS * 7
    sold = history(db, store, product_id, branch_ids, end, past_days) if end else {}
    past_dates = [end - timedelta(days=past_days - 1 - i) for i in range(past_days)] if end else []
    past = [{"date": d.isoformat(), "value": sold.get(d, 0.0)} for d in past_dates]
    rows = []
    if run is not None:
        rows = (
            db.execute(
                select(Forecast)
                .where(
                    Forecast.store_id == store.id,
                    Forecast.run_id == run.id,
                    Forecast.product_id == product_id,
                    Forecast.branch_id.in_(branch_ids),
                )
                .order_by(Forecast.date)
            )
            .scalars()
            .all()
        )
    by_day: dict[date, dict] = {}
    models: dict[str, dict] = {}
    for row in rows:
        point = by_day.setdefault(row.date, {"value": 0.0, "low": 0.0, "high": 0.0})
        point["value"] += row.value
        point["low"] += row.low
        point["high"] += row.high
        models[str(row.branch_id)] = {
            "branch_id": str(row.branch_id),
            "model": row.model,
            "wape": row.wape,
            "confidence": row.confidence,
        }
    branches = branch_info(db, store.id)
    for branch_id, info in models.items():
        info["branch"] = branches.get(branch_id)
    forecast = [
        {"date": d.isoformat(), **{k: round(v, 2) for k, v in p.items()}}
        for d, p in sorted(by_day.items())
    ][:days]
    picked = list(models.values())
    names = {m["model"] for m in picked}
    wapes = [m["wape"] for m in picked if m["wape"] is not None]
    return {
        "product": product_info(db, store.id, [product_id]).get(str(product_id)),
        "history": past,
        "forecast": forecast,
        "branches": picked,
        "model": (names.pop() if len(names) == 1 else "mixed") if picked else None,
        "wape": round(sum(wapes) / len(wapes), 4) if wapes else None,
        "confidence": "low" if any(m["confidence"] == "low" for m in picked) else "normal",
        "total": round(sum(p["value"] for p in forecast), 2),
    }


# ---------- Velocity ----------


def velocity(
    db: Session, store: Store, branch_ids: set[uuid.UUID], days: int = VELOCITY_DAYS
) -> list[dict]:
    """Units sold per day in the last 28 days, per product (the chosen branches together).
    Products are ranked: top 20% fast, bottom 30% slow, the rest middle."""
    end = data_end(db, store)
    if end is None:
        return []
    zone = ZoneInfo(store.timezone)
    start = end - timedelta(days=days - 1)
    rows = db.execute(
        select(
            BillLine.product_id,
            func.sum(BillLine.qty),
            func.sum(BillLine.qty * BillLine.unit_price - BillLine.discount),
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(
            Bill.store_id == store.id,
            BillLine.store_id == store.id,
            Bill.branch_id.in_(branch_ids),
            Bill.sold_at >= datetime.combine(start, time.min, zone),
            Bill.sold_at < datetime.combine(end + timedelta(days=1), time.min, zone),
        )
        .group_by(BillLine.product_id)
    )
    per_day, revenue = {}, {}
    for product_id, qty, value in rows:
        per_day[str(product_id)] = max(0.0, float(qty)) / days
        revenue[str(product_id)] = max(0.0, float(value or 0)) / days
    classes = velocity_classes(per_day)
    products = product_info(db, store.id, per_day)
    items = [
        {
            "product": products.get(pid),
            "units_per_day": round(per_day[pid], 3),
            "sales_per_day": round(revenue[pid], 2),
            "class": classes[pid],
        }
        for pid in per_day
    ]
    items.sort(key=lambda r: -r["units_per_day"])
    return items
