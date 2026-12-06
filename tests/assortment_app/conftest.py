"""Fixture data for the Assortment tests: a store with known buying patterns.

Store "Pattern Mart", branches BR01 and BR02, 700 bills over two months (Oct-Nov 2026):
  - every 2nd bill has Tea + Sugar         (Tea and Sugar are in different categories)
  - every 3rd bill has Chips + Cola
  - every bill also has one "filler" product (10 different ones)
  - 20 refund bills with Tea + Chips (must be ignored)
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import insert

from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Role

N_BILLS = 700
START = datetime(2026, 10, 1, 10, 0, tzinfo=UTC)


def _product(store_id, name, category):
    return Product(
        id=uuid.uuid4(),
        store_id=store_id,
        sku=name.upper(),
        name=name,
        name_key=name.lower(),
        category=category,
        is_active=True,
    )


def add_sales(db, store, branches, n_bills=N_BILLS, refunds=20) -> dict[str, Product]:
    items = {
        "Tea": _product(store.id, "Tea", "Tea & Coffee"),
        "Sugar": _product(store.id, "Sugar", "Groceries"),
        "Chips": _product(store.id, "Chips", "Snacks"),
        "Cola": _product(store.id, "Cola", "Beverages"),
    }
    fillers = [_product(store.id, f"Filler {i}", "Other") for i in range(10)]
    db.add_all([*items.values(), *fillers])
    db.flush()

    bills, bill_products = [], []
    for i in range(n_bills + refunds):
        refund = i >= n_bills
        branch = branches[i % len(branches)]
        bills.append(
            {
                "store_id": store.id,
                "branch_id": branch.id,
                "bill_no": f"T-{i + 1}",
                "sold_at": START + timedelta(hours=2 * i),
                "total": Decimal(10),
                "source": "upload",
                "is_refund": refund,
            }
        )
        # Fillers change every 6 bills, so they are independent of the Tea and Chips patterns.
        products = [items["Tea"], items["Chips"]] if refund else [fillers[(i // 6) % 10]]
        if not refund and i % 2 == 0:
            products += [items["Tea"], items["Sugar"]]
        if not refund and i % 3 == 0:
            products += [items["Chips"], items["Cola"]]
        bill_products.append((refund, products))

    statement = insert(Bill).returning(Bill.id, sort_by_parameter_order=True)
    bill_ids = list(db.scalars(statement, bills))
    lines = [
        {
            "store_id": store.id,
            "bill_id": bill_id,
            "product_id": product.id,
            "qty": Decimal(-1 if refund else 1),
            "unit_price": Decimal(10),
            "discount": Decimal(0),
        }
        for bill_id, (refund, products) in zip(bill_ids, bill_products, strict=True)
        for product in products
    ]
    db.execute(insert(BillLine), lines)
    db.commit()
    return items


@pytest.fixture
def pattern_store(db, make_store, make_branch, make_user):
    store = make_store("Pattern Mart")
    branches = [make_branch(store, "BR01"), make_branch(store, "BR02")]
    make_user("owner@pattern.pk", Role.STORE_ADMIN, store)
    items = add_sales(db, store, branches)
    return {"store": store, "branches": branches, "items": items}
