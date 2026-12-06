"""Find products that may be the same item written two ways, and merge them on request.

Names are compared only inside the same category with RapidFuzz token_sort_ratio on
cleaned names. Pairs scoring MATCH_THRESHOLD or more become suggestions. We NEVER merge
by ourselves (ADR 0011): a person reviews each pair.
"""

import uuid
from collections import defaultdict
from datetime import UTC, datetime

from rapidfuzz import fuzz, process
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from core.backend.audit import audit
from core.backend.datahub.limits import MATCH_THRESHOLD
from core.backend.datahub.models import (
    BillLine,
    CostHistory,
    Product,
    ProductMatchSuggestion,
    StockLevel,
)
from core.backend.models import User


def find_matches(db: Session, store_id: uuid.UUID, threshold: int = MATCH_THRESHOLD) -> int:
    """Save new suggestions for this store. Returns how many were added."""
    products = db.execute(
        select(Product.id, Product.name_key, Product.category).where(
            Product.store_id == store_id, Product.is_active.is_(True)
        )
    ).all()
    groups: dict[str, list] = defaultdict(list)
    for product in products:
        groups[(product.category or "").strip().lower()].append(product)

    known = {
        frozenset(pair)
        for pair in db.execute(
            select(ProductMatchSuggestion.product_a, ProductMatchSuggestion.product_b).where(
                ProductMatchSuggestion.store_id == store_id
            )
        )
    }
    added = 0
    for group in groups.values():
        if len(group) < 2:
            continue
        names = [p.name_key for p in group]
        scores = process.cdist(
            names, names, scorer=fuzz.token_sort_ratio, score_cutoff=threshold, workers=1
        )
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                score = float(scores[i][j])
                if score < threshold:
                    continue
                a, b = sorted((group[i].id, group[j].id), key=str)
                if frozenset((a, b)) in known:
                    continue
                known.add(frozenset((a, b)))
                db.add(
                    ProductMatchSuggestion(
                        store_id=store_id, product_a=a, product_b=b, score=round(score, 1)
                    )
                )
                added += 1
    return added


class MergeProblem(ValueError):
    """The merge cannot be done. The message is shown to the user."""


def merge_products(
    db: Session, suggestion: ProductMatchSuggestion, keep: str, user: User
) -> Product:
    """Move sales lines, stock and cost history to the kept product, then retire the other."""
    if suggestion.status != "new":
        raise MergeProblem("This suggestion was already decided.")
    keep_id, drop_id = (
        (suggestion.product_a, suggestion.product_b)
        if keep == "a"
        else (suggestion.product_b, suggestion.product_a)
    )
    kept, dropped = db.get(Product, keep_id), db.get(Product, drop_id)
    if not kept.is_active or not dropped.is_active:
        raise MergeProblem("One of these products was already merged.")

    lines_moved = db.execute(
        update(BillLine).where(BillLine.product_id == drop_id).values(product_id=keep_id)
    ).rowcount

    # Stock: if both products have a row for the same branch and day, add the quantities.
    kept_stock = {
        (s.branch_id, s.as_of): s
        for s in db.scalars(select(StockLevel).where(StockLevel.product_id == keep_id))
    }
    for row in db.scalars(select(StockLevel).where(StockLevel.product_id == drop_id)).all():
        twin = kept_stock.get((row.branch_id, row.as_of))
        if twin:
            twin.qty += row.qty
            db.delete(row)
        else:
            row.product_id = keep_id
    db.execute(
        update(CostHistory).where(CostHistory.product_id == drop_id).values(product_id=keep_id)
    )

    dropped.is_active = False
    dropped.merged_into_id = keep_id
    if kept.cost_price is None:
        kept.cost_price = dropped.cost_price

    suggestion.status = "merged"
    suggestion.decided_by = user.id
    suggestion.decided_at = datetime.now(UTC)
    # Other open suggestions with the retired product no longer make sense.
    db.execute(
        delete(ProductMatchSuggestion).where(
            ProductMatchSuggestion.status == "new",
            ProductMatchSuggestion.id != suggestion.id,
            or_(
                ProductMatchSuggestion.product_a == drop_id,
                ProductMatchSuggestion.product_b == drop_id,
            ),
        )
    )
    audit(
        db,
        "data.products_merged",
        user,
        kept_id=keep_id,
        kept_name=kept.name,
        merged_id=drop_id,
        merged_name=dropped.name,
        lines_moved=lines_moved,
    )
    return kept
