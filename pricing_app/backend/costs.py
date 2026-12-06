"""Cost change alerts: a product's cost went up (latest cost vs the one before it).

The price that keeps the same margin %:
    new net price = new cost / (1 - old margin %)
    old margin %  = (net price - old cost) / net price
which is the same as   net price x new cost / old cost.
When prices include tax, we add the tax back (x (1 + GST rate)); because tax is a fixed share of
the price, this equals   current shelf price x new cost / old cost.
"""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.backend.datahub.models import CostHistory, Product
from core.backend.models import Store
from pricing_app.backend.margins import gross_price, net_price, tax_rate
from pricing_app.backend.models import CostChangeAlert
from pricing_app.backend.sales import current_prices, data_end

MIN_CHANGE_PCT = 0.5  # smaller increases are not worth an alert


def price_to_keep_margin(
    price: float, old_cost: float, new_cost: float, rate: float
) -> float | None:
    """Shelf price that keeps the old margin % after a cost change. None when there was no
    positive margin to keep (old cost at or above the net price)."""
    net = net_price(price, rate)
    if net <= 0 or old_cost <= 0:
        return None
    old_margin = (net - old_cost) / net
    if old_margin <= 0:
        return None
    return gross_price(new_cost / (1 - old_margin), rate)


def latest_cost_increases(db: Session, store_id) -> list[tuple]:
    """(product_id, old_cost, new_cost, changed_on) for products whose latest cost is higher than
    the cost before it."""
    rows = db.execute(
        select(CostHistory.product_id, CostHistory.cost, CostHistory.valid_from)
        .join(Product, Product.id == CostHistory.product_id)
        .where(CostHistory.store_id == store_id, Product.store_id == store_id)
        .order_by(CostHistory.product_id, CostHistory.valid_from.desc(), CostHistory.id.desc())
    )
    history: dict = {}
    for pid, cost, valid_from in rows:
        entries = history.setdefault(pid, [])
        if len(entries) < 2:
            entries.append((float(cost), valid_from))
    increases = []
    for pid, entries in history.items():
        if len(entries) < 2:
            continue
        (new, changed_on), (old, _) = entries
        if old > 0 and (new - old) / old * 100 >= MIN_CHANGE_PCT:
            increases.append((pid, old, new, changed_on))
    return increases


def refresh_cost_alerts(db: Session, store: Store) -> int:
    """Add an alert for each new cost increase (one per product and change). Returns how many
    were added. The caller commits."""
    increases = latest_cost_increases(db, store.id)
    if not increases:
        return 0
    known = set(
        db.execute(
            select(
                CostChangeAlert.product_id, CostChangeAlert.changed_on, CostChangeAlert.new_cost
            ).where(CostChangeAlert.store_id == store.id)
        ).all()
    )
    end = data_end(db, store)
    prices = current_prices(db, store, end) if end else {}
    rate = tax_rate(store.tax_mode)
    added = 0
    for pid, old, new, changed_on in increases:
        new_cost = Decimal(str(round(new, 2)))
        if (pid, changed_on, new_cost) in known:
            continue
        price = prices.get(str(pid))
        keep = price_to_keep_margin(price, old, new, rate) if price else None
        db.add(
            CostChangeAlert(
                store_id=store.id,
                product_id=pid,
                old_cost=Decimal(str(round(old, 2))),
                new_cost=new_cost,
                change_pct=round((new - old) / old * 100, 2),
                changed_on=changed_on,
                current_price=Decimal(str(round(price, 2))) if price else None,
                price_to_keep_margin=Decimal(str(round(keep, 2))) if keep else None,
                created_at=datetime.now(UTC),
            )
        )
        added += 1
    db.flush()
    return added
