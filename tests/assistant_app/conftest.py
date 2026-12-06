"""Fixture data for the AI Assistant tests: a small store with known sales.

Store "Chat Mart", branches BR01 (Gulshan) and BR02 (DHA). Days are the store's local days.
  yesterday   BR01  bill 1: Tea 2 x 100 + Sugar 1 x 50              = 250
              BR01  bill 2: Tea 1 x 100 - 10 discount               =  90
              BR02  bill 3: Milk 3 x 80                             = 240
              BR01  refund: Tea -1 x 100 (is_refund)                = -100
  10 days ago BR01  bill 4: Sugar 4 x 50                            = 200
Owner, last 7 days, all branches: sales 580, 3 bills, average 193.33, refunds 100;
previous 7 days: sales 200, 1 bill. Staff (BR01 only): sales 340, 2 bills.
"Other Mart" (another store) also sells "Tea": 10,000 yesterday. It must never show up.
"""

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import insert

from assistant_app.backend.llm import FakeProvider, LlmClient
from assistant_app.backend.router import get_llm_client
from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.main import app
from core.backend.models import Role, UserAppAccess, UserBranchAccess


def local_today(store) -> date:
    return datetime.now(ZoneInfo(store.timezone)).date()


def _at(store, day: date) -> datetime:
    return datetime.combine(day, time(12, 0), ZoneInfo(store.timezone))


def add_products(db, store, names: dict[str, str]) -> dict[str, Product]:
    items = {
        name: Product(
            id=uuid.uuid4(),
            store_id=store.id,
            sku=name.upper(),
            name=name,
            name_key=name.lower(),
            category=category,
        )
        for name, category in names.items()
    }
    db.add_all(items.values())
    db.flush()
    return items


def add_bills(db, store, bills: list[tuple]) -> None:
    """bills: (branch, day, bill_no, is_refund, [(product, qty, price, discount)])"""
    rows = [
        {
            "store_id": store.id,
            "branch_id": branch.id,
            "bill_no": bill_no,
            "sold_at": _at(store, day),
            "total": Decimal(sum(q * p - d for _, q, p, d in lines)),
            "source": "upload",
            "is_refund": refund,
        }
        for branch, day, bill_no, refund, lines in bills
    ]
    ids = list(db.scalars(insert(Bill).returning(Bill.id, sort_by_parameter_order=True), rows))
    db.execute(
        insert(BillLine),
        [
            {
                "store_id": store.id,
                "bill_id": bill_id,
                "product_id": product.id,
                "qty": Decimal(qty),
                "unit_price": Decimal(price),
                "discount": Decimal(discount),
            }
            for bill_id, (_, _, _, _, lines) in zip(ids, bills, strict=True)
            for product, qty, price, discount in lines
        ],
    )
    db.commit()


@pytest.fixture
def chat_store(db, make_store, make_branch, make_user):
    store = make_store("Chat Mart")
    br01 = make_branch(store, "BR01", "Gulshan")
    br02 = make_branch(store, "BR02", "DHA")
    owner = make_user("owner@chat.pk", Role.STORE_ADMIN, store)
    staff = make_user("gulshan@chat.pk", Role.STAFF, store)
    db.add_all(
        [
            UserAppAccess(user_id=staff.id, app_key="assistant"),
            UserBranchAccess(user_id=staff.id, branch_id=br01.id),
        ]
    )
    db.commit()
    p = add_products(db, store, {"Tea": "Tea & Coffee", "Sugar": "Groceries", "Milk": "Dairy"})
    today = local_today(store)
    yesterday = today - timedelta(days=1)
    add_bills(
        db,
        store,
        [
            (br01, yesterday, "B1", False, [(p["Tea"], 2, 100, 0), (p["Sugar"], 1, 50, 0)]),
            (br01, yesterday, "B2", False, [(p["Tea"], 1, 100, 10)]),
            (br02, yesterday, "B3", False, [(p["Milk"], 3, 80, 0)]),
            (br01, yesterday, "R1", True, [(p["Tea"], -1, 100, 0)]),
            (br01, today - timedelta(days=10), "B4", False, [(p["Sugar"], 4, 50, 0)]),
        ],
    )

    other = make_store("Other Mart")
    other_branch = make_branch(other, "BR01", "Other main")
    make_user("owner@other.pk", Role.STORE_ADMIN, other)
    q = add_products(db, other, {"Tea": "Tea & Coffee", "Rare Saffron": "Spices"})
    add_bills(db, other, [(other_branch, yesterday, "X1", False, [(q["Tea"], 100, 100, 0)])])
    return {
        "store": store,
        "br01": br01,
        "br02": br02,
        "owner": owner,
        "staff": staff,
        "products": p,
        "other": other,
        "other_branch": other_branch,
    }


@pytest.fixture
def fake_llm():
    """Use a FakeProvider for the API. Call it with the script of the next question(s)."""
    providers: list[FakeProvider] = []

    def _set(*script) -> FakeProvider:
        provider = FakeProvider(script)
        providers.append(provider)
        app.dependency_overrides[get_llm_client] = lambda: LlmClient([provider])
        return provider

    yield _set
    app.dependency_overrides.pop(get_llm_client, None)
