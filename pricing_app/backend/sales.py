"""Read sales for the Pricing app: totals per product, current shelf prices and weekly points.

Refund bills and lines with zero or negative quantity are left out. Days are in the store's
time zone. Pricing works for the whole store (one price in all branches).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Integer, case, cast, func, literal, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Bill, BillLine
from core.backend.models import Store


@dataclass
class WeekPoint:
    week_start: date
    qty: float
    price: float  # average shelf price (quantity weighted), before line discounts
    promo: bool  # most of the week's quantity was sold with a line discount


@dataclass
class ProductSales:
    qty: float
    revenue: float  # what customers paid: qty x price - discounts (with tax if prices include it)


def data_end(db: Session, store: Store) -> date | None:
    """The last day with sales for the store (in the store's time zone)."""
    last = db.scalar(select(func.max(Bill.sold_at)).where(Bill.store_id == store.id))
    return last.astimezone(ZoneInfo(store.timezone)).date() if last else None


def day_bounds(store: Store, start: date, end: date) -> tuple[datetime, datetime]:
    """From the start of `start` to the end of `end`, in the store's time zone."""
    zone = ZoneInfo(store.timezone)
    return (
        datetime.combine(start, time.min, zone),
        datetime.combine(end + timedelta(days=1), time.min, zone),
    )


def _sold_lines(store: Store, start: date, end: date):
    low, high = day_bounds(store, start, end)
    return (
        Bill.store_id == store.id,
        BillLine.store_id == store.id,
        Bill.is_refund.is_(False),
        BillLine.qty > 0,
        Bill.sold_at >= low,
        Bill.sold_at < high,
    )


def product_sales(db: Session, store: Store, start: date, end: date) -> dict[str, ProductSales]:
    """Quantity and money taken per product in the period."""
    rows = db.execute(
        select(
            BillLine.product_id,
            func.sum(BillLine.qty),
            func.sum(BillLine.qty * BillLine.unit_price - BillLine.discount),
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(*_sold_lines(store, start, end))
        .group_by(BillLine.product_id)
    )
    return {str(pid): ProductSales(float(qty), float(revenue)) for pid, qty, revenue in rows}


def current_prices(db: Session, store: Store, end: date, days: int = 28) -> dict[str, float]:
    """The shelf price of each product: the price sold most (by quantity) in the last `days`
    days of data, the latest one on a tie. Promotions or one-off prices do not win easily."""
    rows = db.execute(
        select(
            BillLine.product_id,
            BillLine.unit_price,
            func.sum(BillLine.qty),
            func.max(Bill.sold_at),
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(*_sold_lines(store, end - timedelta(days=days - 1), end))
        .group_by(BillLine.product_id, BillLine.unit_price)
    )
    best: dict[str, tuple[float, datetime, float]] = {}
    for pid, price, qty, last in rows:
        key = str(pid)
        candidate = (float(qty), last, float(price))
        if key not in best or candidate[:2] > best[key][:2]:
            best[key] = candidate
    return {pid: value[2] for pid, value in best.items()}


def weekly_points(
    db: Session,
    store: Store,
    end: date,
    weeks: int,
    product_ids: list[uuid.UUID] | None = None,
) -> dict[str, list[WeekPoint]]:
    """Weekly quantity and average price per product, in 7-day blocks counted back from `end`
    (so every week is complete). Weeks without sales of a product are left out."""
    start = end - timedelta(days=7 * weeks - 1)
    day = func.date(func.timezone(store.timezone, Bill.sold_at))
    week_index = cast(literal(end, Date) - day, Integer) // 7
    discounted = func.sum(case((BillLine.discount > 0, BillLine.qty), else_=0))
    query = (
        select(
            BillLine.product_id,
            week_index.label("week"),
            func.sum(BillLine.qty),
            func.sum(BillLine.qty * BillLine.unit_price),
            discounted,
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(*_sold_lines(store, start, end))
        .group_by(BillLine.product_id, "week")
    )
    if product_ids is not None:
        query = query.where(BillLine.product_id.in_(product_ids))
    points: dict[str, list[WeekPoint]] = defaultdict(list)
    for pid, week, qty, value, promo_qty in db.execute(query):
        qty = float(qty)
        if qty <= 0:
            continue
        points[str(pid)].append(
            WeekPoint(
                week_start=end - timedelta(days=int(week) * 7 + 6),
                qty=qty,
                price=float(value) / qty,
                promo=float(promo_qty) >= 0.5 * qty,
            )
        )
    for rows in points.values():
        rows.sort(key=lambda p: p.week_start)
    return dict(points)


def recent_weekly_qty(points: list[WeekPoint], end: date, weeks: int = 8) -> float:
    """Average units sold per week over the last `weeks` weeks (weeks with no sales count as 0)."""
    since = end - timedelta(days=7 * weeks - 1)
    return sum(p.qty for p in points if p.week_start >= since) / weeks
