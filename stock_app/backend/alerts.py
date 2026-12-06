"""Stock on hand, stock-out alerts and dead stock.

Stock on hand = the latest stock count (stock_levels, newest as_of) for the product and
branch, minus the net units sold after that day (sales on the count day are taken as already
counted). Never below 0. Products without a stock count get no reorder line or alert.

Stock-out soon: days of cover (stock / average daily forecast) < delivery days.
Dead stock: stock > 0 and no sale in the last 60 days. Money stuck = stock x cost price.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Date, and_, cast, func, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Bill, BillLine, StockLevel
from core.backend.models import Store

DEAD_STOCK_DAYS = 60


@dataclass(frozen=True)
class StockCount:
    qty: float
    as_of: date


def is_stock_out_soon(days_of_cover: float | None, delivery_days: int) -> bool:
    return days_of_cover is not None and days_of_cover < delivery_days


def is_dead_stock(
    stock: float, last_sale: date | None, today: date, days: int = DEAD_STOCK_DAYS
) -> bool:
    """Stock on the shelf and no sale for `days` days (or never)."""
    if stock <= 0:
        return False
    return last_sale is None or (today - last_sale).days >= days


def money_stuck(stock: float, cost_price: float | None) -> float | None:
    return round(stock * cost_price, 2) if cost_price is not None else None


def latest_counts(db: Session, store_id: uuid.UUID) -> dict[tuple[str, str], StockCount]:
    """The newest stock count per (branch_id, product_id)."""
    newest = (
        select(
            StockLevel.branch_id,
            StockLevel.product_id,
            func.max(StockLevel.as_of).label("as_of"),
        )
        .where(StockLevel.store_id == store_id)
        .group_by(StockLevel.branch_id, StockLevel.product_id)
        .subquery()
    )
    rows = db.execute(
        select(StockLevel.branch_id, StockLevel.product_id, StockLevel.qty, StockLevel.as_of)
        .join(
            newest,
            and_(
                StockLevel.branch_id == newest.c.branch_id,
                StockLevel.product_id == newest.c.product_id,
                StockLevel.as_of == newest.c.as_of,
            ),
        )
        .where(StockLevel.store_id == store_id)
    )
    return {(str(b), str(p)): StockCount(float(q), d) for b, p, q, d in rows}


def stock_on_hand(db: Session, store: Store) -> dict[tuple[str, str], float]:
    """Latest count minus net sales after the count day, never below 0."""
    counts = latest_counts(db, store.id)
    if not counts:
        return {}
    zone = ZoneInfo(store.timezone)
    oldest = min(c.as_of for c in counts.values())
    day = cast(func.timezone(store.timezone, Bill.sold_at), Date)
    rows = db.execute(
        select(Bill.branch_id, BillLine.product_id, day, func.sum(BillLine.qty))
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(Bill.store_id == store.id, BillLine.store_id == store.id)
        .where(Bill.sold_at >= datetime.combine(oldest + timedelta(days=1), time.min, zone))
        .group_by(Bill.branch_id, BillLine.product_id, day)
    )
    sold_after: dict[tuple[str, str], float] = {}
    for branch_id, product_id, sale_day, qty in rows:
        key = (str(branch_id), str(product_id))
        count = counts.get(key)
        if count is not None and sale_day > count.as_of:
            sold_after[key] = sold_after.get(key, 0.0) + float(qty)
    return {key: max(0.0, count.qty - sold_after.get(key, 0.0)) for key, count in counts.items()}


def last_sale_days(db: Session, store: Store) -> dict[tuple[str, str], date]:
    """The last day each product sold (net quantity > 0 on a bill line) in each branch."""
    day = cast(func.timezone(store.timezone, func.max(Bill.sold_at)), Date)
    rows = db.execute(
        select(Bill.branch_id, BillLine.product_id, day)
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(Bill.store_id == store.id, BillLine.store_id == store.id, BillLine.qty > 0)
        .group_by(Bill.branch_id, BillLine.product_id)
    )
    return {(str(b), str(p)): d for b, p, d in rows}
