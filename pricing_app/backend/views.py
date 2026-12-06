"""Read helpers shared by the API (router.py) and the AI Assistant tools (tools.py).

Every function takes the store ID and only reads that store's rows.
"""

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Product
from pricing_app.backend.models import CostChangeAlert, Elasticity, PriceSuggestion


def _num(value) -> float | None:
    return float(value) if value is not None else None


def suggestion_dict(s: PriceSuggestion, product: Product) -> dict:
    return {
        "id": str(s.id),
        "run_id": str(s.run_id) if s.run_id else None,
        "product": {
            "id": str(product.id),
            "name": product.name,
            "sku": product.sku,
            "category": product.category,
        },
        "current_price": float(s.current_price),
        "cost": float(s.cost),
        "suggested_price": float(s.suggested_price),
        "change_pct": round((float(s.suggested_price) / float(s.current_price) - 1) * 100, 2),
        "elasticity": s.elasticity,
        "elasticity_source": s.elasticity_source,
        "reason": s.reason,
        "expected_qty_change_pct": s.expected_qty_change_pct,
        "expected_profit_change": s.expected_profit_change,
        "status": s.status,
        "decided_at": s.decided_at.isoformat() if s.decided_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


def suggestions(
    db: Session,
    store_id: uuid.UUID,
    statuses: tuple[str, ...] | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[int, list[dict]]:
    """Suggestions, biggest expected profit gain first."""
    where = [PriceSuggestion.store_id == store_id, Product.store_id == store_id]
    if statuses:
        where.append(PriceSuggestion.status.in_(statuses))
    total = db.scalar(
        select(func.count())
        .select_from(PriceSuggestion)
        .join(Product, Product.id == PriceSuggestion.product_id)
        .where(*where)
    )
    rows = db.execute(
        select(PriceSuggestion, Product)
        .join(Product, Product.id == PriceSuggestion.product_id)
        .where(*where)
        .order_by(PriceSuggestion.expected_profit_change.desc(), Product.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return total or 0, [suggestion_dict(s, p) for s, p in rows]


def alert_dict(a: CostChangeAlert, product: Product) -> dict:
    return {
        "id": str(a.id),
        "product": {
            "id": str(product.id),
            "name": product.name,
            "sku": product.sku,
            "category": product.category,
        },
        "old_cost": float(a.old_cost),
        "new_cost": float(a.new_cost),
        "change_pct": a.change_pct,
        "changed_on": a.changed_on.isoformat(),
        "current_price": _num(a.current_price),
        "price_to_keep_margin": _num(a.price_to_keep_margin),
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
    }


def cost_alerts(
    db: Session, store_id: uuid.UUID, open_only: bool = True, since: date | None = None
) -> list[dict]:
    query = (
        select(CostChangeAlert, Product)
        .join(Product, Product.id == CostChangeAlert.product_id)
        .where(CostChangeAlert.store_id == store_id, Product.store_id == store_id)
    )
    if open_only:
        query = query.where(CostChangeAlert.resolved_at.is_(None))
    if since:
        query = query.where(CostChangeAlert.changed_on >= since)
    rows = db.execute(
        query.order_by(CostChangeAlert.changed_on.desc(), CostChangeAlert.change_pct.desc())
    )
    return [alert_dict(a, p) for a, p in rows]


def elasticity_for(db: Session, run_id: uuid.UUID | None, product_id: uuid.UUID) -> dict | None:
    if run_id is None:
        return None
    row = db.scalar(
        select(Elasticity).where(Elasticity.run_id == run_id, Elasticity.product_id == product_id)
    )
    if row is None:
        return None
    return {"value": row.value, "r2": row.r2, "points": row.points, "source": row.source}


def elasticity_list(db: Session, store_id: uuid.UUID, run_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(Elasticity, Product)
        .join(Product, Product.id == Elasticity.product_id)
        .where(Elasticity.run_id == run_id, Elasticity.store_id == store_id)
        .order_by(Elasticity.source.desc(), Product.name)
    )
    return [
        {
            "product": {
                "id": str(p.id),
                "name": p.name,
                "sku": p.sku,
                "category": p.category,
            },
            "value": e.value,
            "r2": e.r2,
            "points": e.points,
            "source": e.source,
        }
        for e, p in rows
    ]
