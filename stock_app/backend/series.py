"""Daily sales series per product and branch.

- Quantity per day = sum of bill line quantities. Refund lines have a negative quantity, so
  they subtract. A day that ends below 0 (more refunds than sales) counts as 0.
- Days without sales are filled with 0.
- Price per day = average unit price of the sold units that day; days without sales take the
  last known price (forward fill).
- Days are counted in the store's time zone. Period: the last 365 days up to the last day
  with sales.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sqlalchemy import Date, case, cast, func, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Store

HISTORY_DAYS = 365


@dataclass
class SeriesSet:
    """All daily series of a store, as one matrix (one row per product and branch)."""

    keys: list[tuple[str, str]]  # (branch_id, product_id)
    days: pd.DatetimeIndex
    qty: np.ndarray  # shape (n_series, n_days)
    price: np.ndarray  # same shape, NaN before the first known price
    categories: list[str] = field(default_factory=list)  # one per series

    @property
    def end(self) -> date:
        return self.days[-1].date()

    def __len__(self) -> int:
        return len(self.keys)


def data_end(db: Session, store: Store) -> date | None:
    """The last day with sales for the store (in the store's time zone)."""
    last = db.scalar(select(func.max(Bill.sold_at)).where(Bill.store_id == store.id))
    return last.astimezone(ZoneInfo(store.timezone)).date() if last else None


def build_series(
    rows: list[tuple] | pd.DataFrame,
    start: date,
    end: date,
    categories: dict[str, str] | None = None,
) -> SeriesSet:
    """Turn (branch_id, product_id, day, qty, sold_value, sold_qty) rows into daily series.

    The rows may be bill lines or daily sums; they are summed per product, branch and day.
    sold_value and sold_qty count only units sold (not refunds) and give the day's price.
    """
    columns = ["branch_id", "product_id", "day", "qty", "sold_value", "sold_qty"]
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows, columns=columns)
    days = pd.date_range(start, end, freq="D")
    if frame.empty:
        empty = np.zeros((0, len(days)))
        return SeriesSet([], days, empty, empty.copy(), [])

    frame = frame.astype({"branch_id": str, "product_id": str})
    frame["day"] = pd.to_datetime(frame["day"])
    frame = frame[(frame["day"] >= days[0]) & (frame["day"] <= days[-1])]
    for column in ("qty", "sold_value", "sold_qty"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0.0).astype(float)
    daily = frame.groupby(["branch_id", "product_id", "day"], as_index=False)[
        ["qty", "sold_value", "sold_qty"]
    ].sum()
    daily["price"] = daily["sold_value"] / daily["sold_qty"].where(daily["sold_qty"] > 0)

    keys = sorted({(b, p) for b, p in zip(daily["branch_id"], daily["product_id"], strict=True)})
    index = {key: i for i, key in enumerate(keys)}
    rows_idx = np.array(
        [index[(b, p)] for b, p in zip(daily["branch_id"], daily["product_id"], strict=True)]
    )
    cols_idx = ((daily["day"] - days[0]).dt.days).to_numpy()
    qty = np.zeros((len(keys), len(days)))
    qty[rows_idx, cols_idx] = daily["qty"].to_numpy()
    qty = np.clip(qty, 0, None)

    price = np.full((len(keys), len(days)), np.nan)
    price[rows_idx, cols_idx] = daily["price"].to_numpy()
    price = pd.DataFrame(price).ffill(axis=1).to_numpy()

    names = categories or {}
    cats = [names.get(p) or "Other" for _, p in keys]
    return SeriesSet(keys, days, qty, price, cats)


def load_series(
    db: Session, store: Store, end: date | None = None, history_days: int = HISTORY_DAYS
) -> SeriesSet:
    """Daily series of every product and branch with sales in the period."""
    end = end or data_end(db, store)
    if end is None:
        return build_series([], date.today(), date.today())
    first = db.scalar(select(func.min(Bill.sold_at)).where(Bill.store_id == store.id))
    zone = ZoneInfo(store.timezone)
    start = max(end - timedelta(days=history_days - 1), first.astimezone(zone).date())

    day = cast(func.timezone(store.timezone, Bill.sold_at), Date)
    sold = case((BillLine.qty > 0, BillLine.qty), else_=0)
    query = (
        select(
            Bill.branch_id,
            BillLine.product_id,
            day.label("day"),
            func.sum(BillLine.qty),
            func.sum(sold * BillLine.unit_price),
            func.sum(sold),
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(Bill.store_id == store.id, BillLine.store_id == store.id)
        .where(Bill.sold_at >= datetime.combine(start, time.min, zone))  # uses the index
        .where(day >= start, day <= end)
        .group_by(Bill.branch_id, BillLine.product_id, day)
    )
    rows = [tuple(r) for r in db.execute(query)]
    categories = {
        str(i): c
        for i, c in db.execute(
            select(Product.id, Product.category).where(Product.store_id == store.id)
        )
    }
    return build_series(rows, start, end, categories)


def history_days(series: SeriesSet) -> np.ndarray:
    """Days from each series' first sale to the end of the period (inclusive)."""
    sold = series.qty > 0
    first = np.where(sold.any(axis=1), sold.argmax(axis=1), series.qty.shape[1])
    return series.qty.shape[1] - first


def key_uuid(key: tuple[str, str]) -> tuple[uuid.UUID, uuid.UUID]:
    return uuid.UUID(key[0]), uuid.UUID(key[1])
