"""Suggested questions: only for tools this user can use, with a real branch and product name."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assistant_app.backend.registry import Tool
from core.backend.access import user_branch_ids
from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Branch, User

MAX_SUGGESTIONS = 6

TEMPLATES: dict[str, list[str]] = {
    "sales_summary": ["What were my sales last week?", "آج کی سیل کتنی ہوئی؟"],
    "top_products": ["What were my top 5 products this month?"],
    "reorder_list": ["Which items should I reorder in {branch}?"],
    "low_margin_products": ["Which products are below my minimum margin?"],
    "bought_together": ["What do customers buy with {product}?"],
    "stock_out_soon": ["Which products will run out soon?"],
    "dead_stock": ["Which products have not sold for 60 days?"],
    "cost_increases": ["Which costs went up in the last 30 days?"],
    "price_suggestions": ["Which price changes do you suggest?"],
    "product_forecast": ["How many {product} will I sell in the next 7 days?"],
    "top_pairs": ["Which products are often bought together?"],
    "top_bundles": ["Which bundles should I make?"],
}


def _first_branch(db: Session, user: User) -> str | None:
    allowed = user_branch_ids(db, user)
    if not allowed:
        return None
    return db.scalar(
        select(Branch.code).where(Branch.id.in_(allowed)).order_by(Branch.code).limit(1)
    )


def _popular_product(db: Session, user: User) -> str | None:
    """The product with the most bill lines in the last 90 days of the store."""
    since = datetime.now(UTC) - timedelta(days=90)
    return db.scalar(
        select(Product.name)
        .join(BillLine, BillLine.product_id == Product.id)
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(
            Product.store_id == user.store_id,
            Bill.store_id == user.store_id,
            Bill.sold_at >= since,
            Bill.is_refund.is_(False),
        )
        .group_by(Product.id, Product.name)
        .order_by(func.count().desc())
        .limit(1)
    )


def suggested_questions(db: Session, user: User, tools: list[Tool]) -> list[str]:
    names = {tool.name for tool in tools}
    branch = _first_branch(db, user)
    needs_product = names & {"bought_together", "product_forecast"}
    product = _popular_product(db, user) if needs_product else None
    out: list[str] = []
    for name, templates in TEMPLATES.items():
        if name not in names:
            continue
        for template in templates:
            if "{branch}" in template and not branch:
                continue
            if "{product}" in template and not product:
                continue
            out.append(template.format(branch=branch, product=product))
    return out[:MAX_SUGGESTIONS]
