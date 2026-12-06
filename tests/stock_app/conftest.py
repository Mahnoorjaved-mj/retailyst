"""Fixture data for the Stock tests: a small store with known sales and stock counts.

Store "Stock Mart", branches BR01 and BR02, 84 days of sales (7 Sep - 29 Nov 2026), one
bill per branch per day:
  - Milk (Dairy, cost 100): 10 a day in each branch
  - Bread (Bakery): 4 a day in BR01 only
  - Tea (Drinks): 2 a day in BR01, only in the last 30 days (short history: low confidence)
  - Soap (Home, cost 50): one sale on the first day only (dead stock)
  - one refund bill in BR01 on the last day: Milk -1
Stock counts on 27 Nov 2026 (BR01): Milk 25, Bread 200, Tea 30, Soap 40; (BR02): Milk 500.
Sales on 28 and 29 Nov are taken off the counts.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import insert

from core.backend.datahub.models import Bill, BillLine, Product, StockLevel
from core.backend.models import Role

DAYS = 84
FIRST = date(2026, 9, 7)
LAST = FIRST + timedelta(days=DAYS - 1)  # 29 Nov 2026
COUNT_DAY = date(2026, 11, 27)


def _product(store_id, name, category, cost=None):
    return Product(
        id=uuid.uuid4(),
        store_id=store_id,
        sku=name.upper(),
        name=name,
        name_key=name.lower(),
        category=category,
        cost_price=Decimal(cost) if cost is not None else None,
        is_active=True,
    )


def add_stock_sales(db, store, branches) -> dict[str, Product]:
    items = {
        "Milk": _product(store.id, "Milk", "Dairy", 100),
        "Bread": _product(store.id, "Bread", "Bakery"),
        "Tea": _product(store.id, "Tea", "Drinks"),
        "Soap": _product(store.id, "Soap", "Home", 50),
    }
    db.add_all(items.values())
    db.flush()

    bills, bill_lines = [], []
    for d in range(DAYS):
        day = FIRST + timedelta(days=d)
        for b, branch in enumerate(branches):
            lines = [("Milk", 10)]
            if b == 0:
                lines.append(("Bread", 4))
                if d >= DAYS - 30:
                    lines.append(("Tea", 2))
                if d == 0:
                    lines.append(("Soap", 1))
            bills.append((branch, f"{branch.code}-{d}", day, False))
            bill_lines.append(lines)
    bills.append((branches[0], "REFUND-1", LAST, True))
    bill_lines.append([("Milk", -1)])

    rows = [
        {
            "store_id": store.id,
            "branch_id": branch.id,
            "bill_no": bill_no,
            "sold_at": datetime(day.year, day.month, day.day, 6, 0, tzinfo=UTC),
            "total": Decimal(100),
            "source": "upload",
            "is_refund": refund,
        }
        for branch, bill_no, day, refund in bills
    ]
    statement = insert(Bill).returning(Bill.id, sort_by_parameter_order=True)
    bill_ids = list(db.scalars(statement, rows))
    db.execute(
        insert(BillLine),
        [
            {
                "store_id": store.id,
                "bill_id": bill_id,
                "product_id": items[name].id,
                "qty": Decimal(qty),
                "unit_price": Decimal(10),
                "discount": Decimal(0),
            }
            for bill_id, lines in zip(bill_ids, bill_lines, strict=True)
            for name, qty in lines
        ],
    )
    counts = [(0, "Milk", 25), (0, "Bread", 200), (0, "Tea", 30), (0, "Soap", 40), (1, "Milk", 500)]
    db.execute(
        insert(StockLevel),
        [
            {
                "store_id": store.id,
                "branch_id": branches[b].id,
                "product_id": items[name].id,
                "qty": Decimal(qty),
                "as_of": COUNT_DAY,
            }
            for b, name, qty in counts
            if b < len(branches)
        ],
    )
    db.commit()
    return items


@pytest.fixture
def stock_store(db, make_store, make_branch, make_user):
    store = make_store("Stock Mart")
    branches = [make_branch(store, "BR01", "Main"), make_branch(store, "BR02", "Second")]
    make_user("owner@stock.pk", Role.STORE_ADMIN, store)
    items = add_stock_sales(db, store, branches)
    return {"store": store, "branches": branches, "items": items}
