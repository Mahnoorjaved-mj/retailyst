"""Home page: key sales numbers and today's top actions from all apps.

Numbers come from our own queries. Actions come from each app's read-only tools, so the
same access rules apply: an app or feature the user cannot open is simply left out.
"""

import logging
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import case, func, select

from core.backend.access import AccessDenied, user_branch_ids
from core.backend.datahub.models import Bill
from core.backend.deps import ActiveStore, CurrentUser, DbSession

router = APIRouter(prefix="/home", tags=["home"])
log = logging.getLogger("retailyst.home")
STOCK_LIST_CAP = 200  # the Stock tools return at most 200 rows


def _count(rows: list, cap: int) -> str:
    return f"{cap}+" if len(rows) >= cap else str(len(rows))


def _money(value) -> float:
    return float(round(Decimal(value or 0), 2))


def _sales(db, store_id, branch_ids, start, end) -> dict:
    """Net sales (refund bills count as negative) and the number of normal bills."""
    row = db.execute(
        select(
            func.coalesce(func.sum(Bill.total), 0),
            func.count().filter(Bill.is_refund.is_(False)),
            func.coalesce(func.sum(case((Bill.is_refund.is_(False), Bill.total), else_=0)), 0),
        ).where(
            Bill.store_id == store_id,
            Bill.branch_id.in_(branch_ids),
            Bill.sold_at >= start,
            Bill.sold_at < end,
        )
    ).one()
    net, bills, gross = row
    return {
        "sales": _money(net),
        "bills": bills,
        "average_bill": _money(Decimal(gross) / bills) if bills else 0.0,
    }


def _actions(db, user, branch_id) -> list[dict]:
    """Each action is optional: skipped when the app or feature is off or has no results."""
    actions: list[dict] = []

    def add(fetch, build):
        try:
            rows = fetch()
        except AccessDenied:
            return
        except Exception:  # the app has no results yet, or failed: never break the home page
            log.exception("Home action failed")
            db.rollback()
            return
        if rows:
            actions.append(build(rows))

    def stock_tools():
        from stock_app.backend import tools

        return tools

    def pricing_tools():
        from pricing_app.backend import tools

        return tools

    def assortment_tools():
        from assortment_app.backend import tools

        return tools

    add(
        lambda: stock_tools().reorder_list(db, user, branch_id, limit=STOCK_LIST_CAP),
        lambda rows: {
            "app": "stock",
            "kind": "reorder",
            "title": f"{_count(rows, STOCK_LIST_CAP)} items to reorder",
            "detail": ", ".join(r["product"] for r in rows[:3] if r["product"]),
            "count": len(rows),
            "link": "/stock/reorder",
        },
    )
    add(
        lambda: stock_tools().stock_out_soon(db, user, branch_id),
        lambda rows: {
            "app": "stock",
            "kind": "stock_out_soon",
            "title": f"{len(rows)} items running out soon",
            "detail": rows[0]["reason"] or rows[0]["product"],
            "count": len(rows),
            "link": "/stock/alerts",
        },
    )
    add(
        lambda: pricing_tools().cost_increases(db, user, days=30),
        lambda rows: {
            "app": "pricing",
            "kind": "cost_increases",
            "title": f"{len(rows)} cost increases in the last 30 days",
            "detail": ", ".join(r["product"] for r in rows[:3]),
            "count": len(rows),
            "link": "/pricing/cost-alerts",
        },
    )
    add(
        lambda: pricing_tools().price_suggestions(db, user, limit=10_000),
        lambda rows: {
            "app": "pricing",
            "kind": "price_suggestions",
            "title": f"{len(rows)} price suggestions waiting",
            "detail": rows[0]["reason"],
            "count": len(rows),
            "link": "/pricing/suggestions",
        },
    )
    add(
        lambda: assortment_tools().top_pairs(db, user, branch_id, limit=1),
        lambda rows: {
            "app": "assortment",
            "kind": "top_pair",
            "title": f"Strongest pair: {rows[0]['if_bought']} + {rows[0]['also_bought']}",
            "detail": (
                f"{rows[0]['confidence'] * 100:.0f}% of bills with {rows[0]['if_bought']} "
                f"also have {rows[0]['also_bought']}."
            ),
            "count": 1,
            "link": "/assortment/bought-together",
        },
    )
    return actions


@router.get("")
def home(
    user: CurrentUser,
    store: ActiveStore,
    db: DbSession,
    branch_id: uuid.UUID | None = None,
) -> dict:
    allowed = user_branch_ids(db, user)
    if branch_id is not None and branch_id not in allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this branch.")
    branches = {branch_id} if branch_id else allowed

    zone = ZoneInfo(store.timezone)
    today = datetime.now(zone).date()
    start_today = datetime.combine(today, time.min, zone)
    tomorrow = start_today + timedelta(days=1)
    week_start = start_today - timedelta(days=6)
    previous_start = week_start - timedelta(days=7)

    week = _sales(db, store.id, branches, week_start, tomorrow)
    previous = _sales(db, store.id, branches, previous_start, week_start)
    change = (
        round((week["sales"] - previous["sales"]) / previous["sales"] * 100, 1)
        if previous["sales"]
        else None
    )
    last_sale = db.scalar(
        select(func.max(Bill.sold_at)).where(
            Bill.store_id == store.id, Bill.branch_id.in_(branches)
        )
    )
    return {
        "store_name": store.name,
        "currency": store.currency,
        "branch_id": str(branch_id) if branch_id else None,
        "today": _sales(db, store.id, branches, start_today, tomorrow),
        "this_week": week,
        "last_week": previous,
        "week_change_pct": change,
        "data_up_to": last_sale.astimezone(zone).date().isoformat() if last_sale else None,
        "actions": _actions(db, user, branch_id),
    }
