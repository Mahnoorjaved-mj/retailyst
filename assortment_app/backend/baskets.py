"""Baskets: the set of products in each bill, for a store, period and branch.

Refund bills and lines with zero or negative quantity are left out.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Bill, BillLine
from core.backend.models import Store

PERIODS = {"30d": 30, "90d": 90, "365d": 365}
DEFAULT_PERIOD = "90d"


@dataclass
class Period:
    start: date
    end: date


def data_end(db: Session, store: Store) -> date | None:
    """The last day with sales for the store (in the store's time zone)."""
    last = db.scalar(select(func.max(Bill.sold_at)).where(Bill.store_id == store.id))
    return last.astimezone(ZoneInfo(store.timezone)).date() if last else None


def resolve_period(
    db: Session,
    store: Store,
    period: str = DEFAULT_PERIOD,
    start: date | None = None,
    end: date | None = None,
) -> Period | None:
    """'30d', '90d', '365d' count back from the last day with sales; 'custom' uses start and end."""
    if period == "custom":
        if not start or not end or start > end:
            raise ValueError("A custom period needs a start date before the end date.")
        return Period(start, end)
    last = data_end(db, store)
    if last is None:
        return None
    return Period(last - timedelta(days=PERIODS[period] - 1), last)


def _bounds(store: Store, period: Period) -> tuple[datetime, datetime]:
    zone = ZoneInfo(store.timezone)
    return (
        datetime.combine(period.start, time.min, zone),
        datetime.combine(period.end + timedelta(days=1), time.min, zone),
    )


def load_baskets(
    db: Session, store: Store, period: Period, branch_id: uuid.UUID | None = None
) -> list[frozenset[str]]:
    """One basket (set of product IDs) per bill. Bills with one product are kept: they count
    towards support (a pair's share of all bills)."""
    start, end = _bounds(store, period)
    query = (
        select(BillLine.bill_id, BillLine.product_id)
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(
            Bill.store_id == store.id,
            Bill.is_refund.is_(False),
            BillLine.qty > 0,
            Bill.sold_at >= start,
            Bill.sold_at < end,
        )
    )
    if branch_id is not None:
        query = query.where(Bill.branch_id == branch_id)
    baskets: dict[int, set[str]] = defaultdict(set)
    for bill_id, product_id in db.execute(query):
        baskets[bill_id].add(str(product_id))
    return [frozenset(items) for items in baskets.values()]
