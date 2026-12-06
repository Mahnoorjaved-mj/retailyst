"""Read-only sales tools for the AI Assistant: sales totals and top products.

Rules:
- The store always comes from the logged-in user. Nothing here changes data.
- Branches: a Store Admin sees every branch of the store; staff see only their branches.
  Asking for a branch the user may not see raises AccessDenied.
- Days are in the store's time zone.
- Refunds: refund bills are left out of sales, bills, the average bill and top products
  (the same rule as the Pricing app). Their value is shown on its own as `refunds`, and
  `net_sales` = sales - refunds.
- A line's value is quantity x unit price - line discount.

Periods (today = the store's local date):
  today         today so far, compared with yesterday
  yesterday     yesterday, compared with the day before
  last_7_days   the 7 full days that end yesterday, compared with the 7 days before
  last_30_days  the 30 full days that end yesterday, compared with the 30 days before
  this_month    the 1st of this month to today, compared with the same days of last month
"""

import uuid
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.backend.access import AccessDenied, user_branch_ids
from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Branch, Store, User

PERIODS = ("today", "yesterday", "last_7_days", "last_30_days", "this_month")
PERIOD_LABELS = {
    "today": "today so far",
    "yesterday": "yesterday",
    "last_7_days": "the last 7 days",
    "last_30_days": "the last 30 days",
    "this_month": "this month so far",
}
MAX_TOP = 20


@dataclass(frozen=True)
class Period:
    key: str
    start: date
    end: date  # inclusive
    prev_start: date
    prev_end: date


def store_today(store: Store) -> date:
    return datetime.now(ZoneInfo(store.timezone)).date()


def resolve_period(period: str, today: date) -> Period:
    """The days of a period and of the period before it (both inclusive)."""
    if period not in PERIODS:
        raise ValueError(f"Unknown period '{period}'. Use one of: {', '.join(PERIODS)}.")
    yesterday = today - timedelta(days=1)
    if period == "today":
        return Period(period, today, today, yesterday, yesterday)
    if period == "yesterday":
        before = yesterday - timedelta(days=1)
        return Period(period, yesterday, yesterday, before, before)
    if period in ("last_7_days", "last_30_days"):
        days = 7 if period == "last_7_days" else 30
        start = today - timedelta(days=days)
        return Period(period, start, yesterday, start - timedelta(days=days), start - timedelta(1))
    # this_month: the same number of days at the start of last month (cut at its last day)
    start = today.replace(day=1)
    prev_start = (start - timedelta(days=1)).replace(day=1)
    prev_last = prev_start.replace(day=monthrange(prev_start.year, prev_start.month)[1])
    prev_end = min(prev_start + (today - start), prev_last)
    return Period(period, start, today, prev_start, prev_end)


def _bounds(store: Store, start: date, end: date) -> tuple[datetime, datetime]:
    zone = ZoneInfo(store.timezone)
    return datetime.combine(start, time.min, zone), datetime.combine(
        end + timedelta(days=1), time.min, zone
    )


def _store(db: Session, user: User) -> Store:
    if user.store_id is None:
        raise AccessDenied("This is for store users.")
    store = db.get(Store, user.store_id)
    if store is None or store.status != "active":
        raise AccessDenied("Your store is suspended. Please contact support.")
    return store


def branch_scope(
    db: Session, user: User, branch_id: uuid.UUID | None
) -> tuple[set[uuid.UUID], str]:
    """Branches to read and a label for the answer. Raises AccessDenied for a branch the user
    may not see (also for a branch of another store)."""
    allowed = user_branch_ids(db, user)
    if branch_id is not None:
        if branch_id not in allowed:
            raise AccessDenied("You do not have access to this branch.")
        branch = db.get(Branch, branch_id)
        return {branch_id}, f"{branch.name} ({branch.code})"
    rows = db.execute(
        select(Branch.name, Branch.code).where(Branch.id.in_(allowed)).order_by(Branch.code)
    ).all()
    total = db.scalar(
        select(func.count()).select_from(Branch).where(Branch.store_id == user.store_id)
    )
    if rows and len(rows) == total:
        return allowed, "All branches"
    names = ", ".join(f"{name} ({code})" for name, code in rows) or "none"
    return allowed, f"Your branches: {names}"


def _line_value():
    return BillLine.qty * BillLine.unit_price - BillLine.discount


def _totals(db: Session, store: Store, branches: set[uuid.UUID], start: date, end: date) -> dict:
    low, high = _bounds(store, start, end)
    rows = db.execute(
        select(Bill.is_refund, func.count(func.distinct(Bill.id)), func.sum(_line_value()))
        .join(BillLine, BillLine.bill_id == Bill.id)
        .where(
            Bill.store_id == store.id,
            BillLine.store_id == store.id,
            Bill.branch_id.in_(branches),
            Bill.sold_at >= low,
            Bill.sold_at < high,
        )
        .group_by(Bill.is_refund)
    ).all()
    sales, bills, refunds = 0.0, 0, 0.0
    for is_refund, count, value in rows:
        if is_refund:
            refunds += abs(float(value or 0))
        else:
            bills += int(count)
            sales += float(value or 0)
    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "sales": round(sales, 2),
        "bills": bills,
        "average_bill": round(sales / bills, 2) if bills else 0.0,
        "refunds": round(refunds, 2),
        "net_sales": round(sales - refunds, 2),
    }


def _change_pct(now: float, before: float) -> float | None:
    if not before:
        return None
    return round((now - before) / before * 100, 1)


def _data_up_to(db: Session, store: Store, branches: set[uuid.UUID]) -> str | None:
    last = db.scalar(
        select(func.max(Bill.sold_at)).where(
            Bill.store_id == store.id, Bill.branch_id.in_(branches)
        )
    )
    return last.astimezone(ZoneInfo(store.timezone)).date().isoformat() if last else None


def sales_summary(
    db: Session,
    user: User,
    period: str = "last_7_days",
    branch_id: uuid.UUID | None = None,
    today: date | None = None,
) -> dict:
    """Sales, bills and average bill for a period, compared with the period before."""
    store = _store(db, user)
    branches, branch_label = branch_scope(db, user, branch_id)
    p = resolve_period(period, today or store_today(store))
    current = _totals(db, store, branches, p.start, p.end)
    previous = _totals(db, store, branches, p.prev_start, p.prev_end)
    result = {
        "period": period,
        "period_label": PERIOD_LABELS[period],
        "branch": branch_label,
        "currency": store.currency,
        **current,
        "previous_period": {
            k: previous[k] for k in ("from", "to", "sales", "bills", "average_bill")
        },
        "change_pct": {
            k: _change_pct(current[k], previous[k]) for k in ("sales", "bills", "average_bill")
        },
        "data_up_to": _data_up_to(db, store, branches),
    }
    if period in ("today", "this_month"):
        result["note"] = "The period is not finished yet."
    return result


def top_products(
    db: Session,
    user: User,
    period: str = "last_7_days",
    branch_id: uuid.UUID | None = None,
    limit: int = 10,
    today: date | None = None,
) -> dict:
    """The best-selling products of a period by sales value (refund bills left out)."""
    store = _store(db, user)
    branches, branch_label = branch_scope(db, user, branch_id)
    p = resolve_period(period, today or store_today(store))
    low, high = _bounds(store, p.start, p.end)
    limit = min(max(int(limit), 1), MAX_TOP)
    value = func.sum(_line_value())
    rows = db.execute(
        select(Product.name, func.sum(BillLine.qty), value)
        .select_from(BillLine)
        .join(Bill, Bill.id == BillLine.bill_id)
        .join(Product, Product.id == BillLine.product_id)
        .where(
            Bill.store_id == store.id,
            BillLine.store_id == store.id,
            Product.store_id == store.id,
            Bill.branch_id.in_(branches),
            Bill.is_refund.is_(False),
            Bill.sold_at >= low,
            Bill.sold_at < high,
        )
        .group_by(Product.id, Product.name)
        .order_by(value.desc(), Product.name)
        .limit(limit)
    ).all()
    return {
        "period": period,
        "period_label": PERIOD_LABELS[period],
        "from": p.start.isoformat(),
        "to": p.end.isoformat(),
        "branch": branch_label,
        "currency": store.currency,
        "items": [
            {"product": name, "quantity": round(float(qty), 2), "sales": round(float(val), 2)}
            for name, qty, val in rows
        ],
    }
