"""Fixture data for the Pricing tests: a store with known price reactions.

Store "Price Mart" (prices include tax, 18%), one branch, 20 weeks of sales (one bill per week
and product, so each week's price and units are exact):
  - Biscuit (Snacks): 5 price levels, units = 50,000 x price ^ -1.8 (elastic, b = -1.8), cost 60
  - Chips   (Snacks): always the same price 100 -> gets the Snacks average (category), cost 70
  - Tea     (Drinks): 5 price levels, units = 400 x (price / 500) ^ -0.5 (inelastic), cost 300;
                      cost history 280 -> 300 (a cost increase alert)
  - Rice    (Grocery): always 200, no other Grocery product with an own estimate -> no
                      elasticity, cost 150
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import insert

from core.backend.datahub.models import Bill, BillLine, CostHistory, Product
from core.backend.models import Role

WEEKS = 20
LAST_DAY = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
BISCUIT_PRICES = [100, 95, 105, 110, 90]
TEA_PRICES = [500, 520, 480, 540, 460]


def biscuit_qty(price: float) -> float:
    return round(50_000 * price**-1.8, 3)


def tea_qty(price: float) -> float:
    return round(400 * (price / 500) ** -0.5, 3)


def _product(store_id, name, category, cost) -> Product:
    return Product(
        id=uuid.uuid4(),
        store_id=store_id,
        sku=f"SKU-{name.upper()}",
        name=name,
        name_key=name.lower(),
        category=category,
        cost_price=Decimal(cost),
        is_active=True,
    )


def add_price_sales(db, store, branch) -> dict[str, Product]:
    items = {
        "Biscuit": _product(store.id, "Biscuit", "Snacks", 60),
        "Chips": _product(store.id, "Chips", "Snacks", 70),
        "Tea": _product(store.id, "Tea", "Drinks", 300),
        "Rice": _product(store.id, "Rice", "Grocery", 150),
    }
    db.add_all(items.values())
    db.flush()

    plan = []  # (week, product, qty, price)
    for week in range(WEEKS):
        # Four weeks per price level; the newest weeks use the first price in the list.
        level = (week // 4) % 5
        b_price, t_price = BISCUIT_PRICES[level], TEA_PRICES[level]
        plan += [
            (week, items["Biscuit"], biscuit_qty(b_price), b_price),
            (week, items["Chips"], 30, 100),
            (week, items["Tea"], tea_qty(t_price), t_price),
            (week, items["Rice"], 20, 200),
        ]
    bills = [
        {
            "store_id": store.id,
            "branch_id": branch.id,
            "bill_no": f"P-{i + 1}",
            "sold_at": LAST_DAY - timedelta(days=7 * week),
            "total": Decimal(qty * price).quantize(Decimal("0.01")),
            "source": "upload",
            "is_refund": False,
        }
        for i, (week, _, qty, price) in enumerate(plan)
    ]
    statement = insert(Bill).returning(Bill.id, sort_by_parameter_order=True)
    bill_ids = list(db.scalars(statement, bills))
    db.execute(
        insert(BillLine),
        [
            {
                "store_id": store.id,
                "bill_id": bill_id,
                "product_id": product.id,
                "qty": Decimal(str(qty)),
                "unit_price": Decimal(price),
                "discount": Decimal(0),
            }
            for bill_id, (_, product, qty, price) in zip(bill_ids, plan, strict=True)
        ],
    )
    db.execute(
        insert(CostHistory),
        [
            {
                "store_id": store.id,
                "product_id": items["Tea"].id,
                "cost": Decimal(280),
                "valid_from": date(2026, 9, 1),
            },
            {
                "store_id": store.id,
                "product_id": items["Tea"].id,
                "cost": Decimal(300),
                "valid_from": date(2026, 11, 1),
            },
        ],
    )
    db.commit()
    return items


@pytest.fixture
def price_store(db, make_store, make_branch, make_user):
    store = make_store("Price Mart")
    branch = make_branch(store, "BR01")
    make_user("owner@price.pk", Role.STORE_ADMIN, store)
    items = add_price_sales(db, store, branch)
    return {"store": store, "branch": branch, "items": items}
