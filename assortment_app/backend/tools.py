"""Read-only functions for the AI Assistant (Phase 5). They return plain data.

Each function checks the same access rules as the API: the user's store must be active, the
Assortment app and the feature must be on, and the user must have the app (and the branch).
"""

import uuid

from sqlalchemy.orm import Session

from assortment_app.backend import recommend
from assortment_app.backend.service import latest_run
from core.backend.access import check_access
from core.backend.models import User


def _run(db: Session, user: User, feature: str, branch_id: uuid.UUID | None):
    check_access(db, user, "assortment", feature, branch_id)
    return latest_run(db, user.store_id, branch_id)


def bought_together(
    db: Session, user: User, product_id: str, branch_id: uuid.UUID | None = None, limit: int = 5
) -> list[dict]:
    """Products customers usually buy with this product."""
    run = _run(db, user, "assortment.recommendations", branch_id)
    if run is None:
        return []
    return [
        {
            "product": r["consequent"][0]["name"],
            "confidence": round(r["confidence"], 3),
            "lift": round(r["lift"], 2),
            "bills": r["bills_count"],
        }
        for r in recommend.recommendations(db, run, product_id, limit)
        if r["consequent"]
    ]


def top_pairs(
    db: Session, user: User, branch_id: uuid.UUID | None = None, limit: int = 10
) -> list[dict]:
    """The strongest product pairs (rules with one product on each side)."""
    run = _run(db, user, "assortment.bought_together", branch_id)
    if run is None:
        return []
    pairs = []
    # Many top rules have 2 products on one side; look further to find one-to-one pairs.
    rows = recommend.list_rules(db, run, recommend.RuleFilter(page_size=500))[1]
    for r in rows:
        if len(r["antecedent"]) == 1 and len(r["consequent"]) == 1:
            pairs.append(
                {
                    "if_bought": r["antecedent"][0]["name"],
                    "also_bought": r["consequent"][0]["name"],
                    "confidence": round(r["confidence"], 3),
                    "lift": round(r["lift"], 2),
                    "bills": r["bills_count"],
                }
            )
        if len(pairs) >= limit:
            break
    return pairs


def top_bundles(db: Session, user: User, limit: int = 5) -> list[dict]:
    """Groups of 2 or 3 products often bought together."""
    run = _run(db, user, "assortment.bundles", None)
    if run is None:
        return []
    return [
        {
            "products": [p["name"] for p in b["products"]],
            "bills": b["bills_count"],
            "support": round(b["support"], 4),
            "lift": round(b["lift"], 2),
        }
        for b in recommend.bundles(db, run, limit)
    ]
