"""Read-only functions for the AI Assistant. They return plain data with product names.

Each function checks the same access rules as the API (core.backend.access.check_access): the
user's store must be active, the Pricing app and the feature must be on, and the user must have
the app. Nothing here changes data, and nothing ever changes prices in the POS.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from core.backend.access import check_access
from core.backend.models import Store, User
from pricing_app.backend import views
from pricing_app.backend.margins import product_margins
from pricing_app.backend.rules import load_rules


def _margin_rows(db: Session, user: User):
    check_access(db, user, "pricing", "pricing.margin_view")
    store = db.get(Store, user.store_id)
    rules = load_rules(db, store.id)
    return product_margins(db, store, rules.min_margin_pct), rules


def _short(row) -> dict:
    return {
        "product": row.name,
        "category": row.category,
        "units_sold": round(row.qty, 2),
        "net_sales": round(row.net_revenue, 2),
        "profit": round(row.profit, 2) if row.profit is not None else None,
        "margin_pct": round(row.margin_pct, 1) if row.margin_pct is not None else None,
        "status": row.status,
    }


def margins(db: Session, user: User, category: str | None = None, limit: int = 20) -> list[dict]:
    """Margin per product over the last 90 days of sales, lowest margin first."""
    rows, _ = _margin_rows(db, user)
    if category:
        rows = [r for r in rows if (r.category or "").lower() == category.lower()]
    return [_short(r) for r in rows if r.margin_pct is not None][:limit]


def low_margin_products(db: Session, user: User, limit: int = 20) -> list[dict]:
    """Products below the owner's minimum margin (or below cost), lowest first."""
    rows, rules = _margin_rows(db, user)
    low = [r for r in rows if r.status in ("low", "negative")]
    return [{**_short(r), "min_margin_pct": rules.min_margin_pct} for r in low][:limit]


def price_suggestions(db: Session, user: User, limit: int = 20) -> list[dict]:
    """Suggestions waiting for a decision, biggest expected profit gain first."""
    check_access(db, user, "pricing", "pricing.suggestions")
    _, items = views.suggestions(db, user.store_id, ("new",), page_size=limit)
    return [
        {
            "product": s["product"]["name"],
            "current_price": s["current_price"],
            "suggested_price": s["suggested_price"],
            "change_pct": s["change_pct"],
            "expected_qty_change_pct": s["expected_qty_change_pct"],
            "expected_profit_change_per_week": s["expected_profit_change"],
            "reason": s["reason"],
        }
        for s in items
    ]


def cost_increases(db: Session, user: User, days: int = 30) -> list[dict]:
    """Open cost increase alerts whose new cost started in the last `days` days."""
    check_access(db, user, "pricing", "pricing.cost_alerts")
    since = datetime.now(UTC).date() - timedelta(days=days)
    return [
        {
            "product": a["product"]["name"],
            "old_cost": a["old_cost"],
            "new_cost": a["new_cost"],
            "change_pct": a["change_pct"],
            "changed_on": a["changed_on"],
            "current_price": a["current_price"],
            "price_to_keep_margin": a["price_to_keep_margin"],
        }
        for a in views.cost_alerts(db, user.store_id, open_only=True, since=since)
    ]
