"""Margins per product and category, with the store's tax mode.

Net price = price / (1 + GST_RATE) when the store's prices include tax ('inclusive'),
and the price as it is when they do not ('exclusive').
Margin % = (net price - cost) / net price. Cost is the product's current cost price.
Low margin = below the owner's minimum margin. Negative margin = selling below cost.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.backend.datahub.models import Product
from core.backend.models import Store
from pricing_app.backend.sales import data_end, product_sales

# Pakistan general sales tax on most packaged goods is 18%. One rate for all products is a
# simplification (open question: per-category or per-product tax rates; see docs).
GST_RATE = 0.18
DEFAULT_PERIOD_DAYS = 90


def tax_rate(tax_mode: str) -> float:
    """The rate to take out of shelf prices: GST_RATE for 'inclusive', 0 for 'exclusive'."""
    return GST_RATE if tax_mode == "inclusive" else 0.0


def net_price(price: float, rate: float) -> float:
    return price / (1 + rate)


def gross_price(net: float, rate: float) -> float:
    return net * (1 + rate)


def margin_pct(price: float, cost: float, rate: float) -> float | None:
    """Margin in % of the net price. None when the price is 0 or less."""
    net = net_price(price, rate)
    if net <= 0:
        return None
    return (net - cost) / net * 100


def margin_status(margin: float | None, min_margin_pct: float) -> str:
    if margin is None:
        return "no_cost"
    if margin < 0:
        return "negative"
    if margin < min_margin_pct:
        return "low"
    return "ok"


@dataclass
class MarginRow:
    product_id: str
    name: str
    sku: str | None
    category: str | None
    qty: float
    revenue: float  # what customers paid (with tax if prices include it)
    net_revenue: float
    cost_price: float | None
    cost_total: float | None
    profit: float | None
    avg_price: float
    margin_pct: float | None
    status: str  # ok, low, negative, no_cost

    def as_dict(self) -> dict:
        return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def product_margins(
    db: Session,
    store: Store,
    min_margin_pct: float,
    days: int = DEFAULT_PERIOD_DAYS,
    end: date | None = None,
) -> list[MarginRow]:
    """One row per product sold in the last `days` days of data, worst margin first."""
    end = end or data_end(db, store)
    if end is None:
        return []
    sales = product_sales(db, store, end - timedelta(days=days - 1), end)
    if not sales:
        return []
    rate = tax_rate(store.tax_mode)
    products = db.execute(
        select(Product.id, Product.name, Product.sku, Product.category, Product.cost_price).where(
            Product.store_id == store.id, Product.id.in_(list(sales))
        )
    )
    rows = []
    for pid, name, sku, category, cost in products:
        s = sales[str(pid)]
        net_revenue = net_price(s.revenue, rate)
        unit_cost = float(cost) if cost is not None and cost > 0 else None
        cost_total = unit_cost * s.qty if unit_cost is not None else None
        profit = net_revenue - cost_total if cost_total is not None else None
        margin = profit / net_revenue * 100 if profit is not None and net_revenue > 0 else None
        rows.append(
            MarginRow(
                product_id=str(pid),
                name=name,
                sku=sku,
                category=category,
                qty=s.qty,
                revenue=s.revenue,
                net_revenue=net_revenue,
                cost_price=unit_cost,
                cost_total=cost_total,
                profit=profit,
                avg_price=s.revenue / s.qty if s.qty else 0.0,
                margin_pct=margin,
                status=margin_status(margin, min_margin_pct),
            )
        )
    rows.sort(key=lambda r: (r.margin_pct is None, r.margin_pct or 0.0, r.name.lower()))
    return rows


def category_margins(rows: list[MarginRow], min_margin_pct: float) -> list[dict]:
    """Totals per category, only from products with a cost price."""
    totals: dict[str, dict] = {}
    for row in rows:
        if row.cost_total is None:
            continue
        key = row.category or "No category"
        t = totals.setdefault(key, {"net_revenue": 0.0, "cost_total": 0.0, "products": 0})
        t["net_revenue"] += row.net_revenue
        t["cost_total"] += row.cost_total
        t["products"] += 1
    out = []
    for category, t in totals.items():
        profit = t["net_revenue"] - t["cost_total"]
        margin = profit / t["net_revenue"] * 100 if t["net_revenue"] > 0 else None
        out.append(
            {
                "category": category,
                "products": t["products"],
                "net_revenue": round(t["net_revenue"], 2),
                "profit": round(profit, 2),
                "margin_pct": round(margin, 2) if margin is not None else None,
                "status": margin_status(margin, min_margin_pct),
            }
        )
    out.sort(key=lambda c: (c["margin_pct"] is None, c["margin_pct"] or 0.0))
    return out


def average_margin(rows: list[MarginRow]) -> float | None:
    """Store margin: total profit / total net sales, over products with a cost price."""
    net = sum(r.net_revenue for r in rows if r.cost_total is not None)
    profit = sum(r.profit for r in rows if r.profit is not None)
    return profit / net * 100 if net > 0 else None
