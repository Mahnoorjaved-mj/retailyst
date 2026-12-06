"""Read-only functions for the AI Assistant. They return plain data (names, not IDs).

Each function checks the same access rules as the API: the user's store must be active, the
Stock app and the feature must be on, and the user must have the app (and the branch).
"""

import uuid

from sqlalchemy.orm import Session

from core.backend.access import check_access, user_branch_ids
from core.backend.models import Store, User
from stock_app.backend import results
from stock_app.backend.service import latest_run


def _scope(db: Session, user: User, feature: str, branch_id: uuid.UUID | None) -> set[uuid.UUID]:
    check_access(db, user, "stock", feature, branch_id)
    return {branch_id} if branch_id else user_branch_ids(db, user)


def _branch_name(row: dict) -> str | None:
    return (row.get("branch") or {}).get("name")


def _product_name(row: dict) -> str | None:
    return (row.get("product") or {}).get("name")


def product_forecast(
    db: Session,
    user: User,
    product_id: str,
    branch_id: uuid.UUID | None = None,
    days: int = 7,
) -> dict:
    """Expected sales of one product for the next `days` days (7, 14 or 30)."""
    branches = _scope(db, user, "stock.forecast", branch_id)
    run = latest_run(db, user.store_id)
    if run is None:
        return {"product": None, "days": [], "total": 0, "note": "No forecast has run yet."}
    store = db.get(Store, user.store_id)
    days = min(max(int(days), 1), 30)
    out = results.product_forecast(db, store, run, uuid.UUID(str(product_id)), branches, days)
    return {
        "product": (out["product"] or {}).get("name"),
        "days": [
            {"date": p["date"], "expected": p["value"], "low": p["low"], "high": p["high"]}
            for p in out["forecast"]
        ],
        "total": out["total"],
        "model": out["model"],
        "wape": out["wape"],
        "confidence": out["confidence"],
    }


def reorder_list(
    db: Session, user: User, branch_id: uuid.UUID | None = None, limit: int = 20
) -> list[dict]:
    """Products to order now, most urgent first."""
    branches = _scope(db, user, "stock.reorder_list", branch_id)
    if latest_run(db, user.store_id) is None:
        return []
    rows = results.reorder_list(db, user.store_id, branches, page_size=max(1, min(limit, 200)))[1]
    return [
        {
            "product": _product_name(r),
            "branch": _branch_name(r),
            "stock_on_hand": round(r["stock_on_hand"], 2),
            "days_of_cover": r["days_of_cover"],
            "reorder_qty": r["reorder_qty"],
            "reason": r["reason"],
        }
        for r in rows
    ]


def stock_out_soon(db: Session, user: User, branch_id: uuid.UUID | None = None) -> list[dict]:
    """Products that will run out before the next delivery arrives."""
    branches = _scope(db, user, "stock.stockout_alerts", branch_id)
    return [
        {
            "product": _product_name(r),
            "branch": _branch_name(r),
            "stock": r.get("stock"),
            "days_of_cover": r.get("days_of_cover"),
            "delivery_days": r.get("delivery_days"),
            "reason": r.get("reason"),
        }
        for r in results.open_alerts(db, user.store_id, branches, "stock_out_soon")
    ]


def dead_stock(
    db: Session, user: User, branch_id: uuid.UUID | None = None, limit: int = 20
) -> list[dict]:
    """Products with stock but no sales for 60 days, most money stuck first."""
    branches = _scope(db, user, "stock.dead_stock", branch_id)
    return [
        {
            "product": _product_name(r),
            "branch": _branch_name(r),
            "stock": r.get("stock"),
            "days_without_sales": r.get("days_without_sales"),
            "money_stuck": r.get("money_stuck"),
        }
        for r in results.open_alerts(db, user.store_id, branches, "dead_stock", limit=limit)
    ]
