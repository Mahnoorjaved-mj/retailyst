"""Home page numbers: today, this week vs last week, branch access, other stores."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import insert

from core.backend.datahub.models import Bill
from core.backend.models import Role, UserBranchAccess
from tests.helpers import login_headers


def add_bill(db, store, branch, total, days_ago=0, refund=False, number=[0]):  # noqa: B006
    number[0] += 1
    db.execute(
        insert(Bill),
        [
            {
                "store_id": store.id,
                "branch_id": branch.id,
                "bill_no": f"H-{number[0]}",
                "sold_at": datetime.now(UTC) - timedelta(days=days_ago, minutes=1),
                "total": Decimal(total),
                "source": "upload",
                "is_refund": refund,
            }
        ],
    )
    db.commit()


def test_home_numbers_and_branch_access(client, db, store, make_branch, make_user):
    br01, br02 = make_branch(store, "BR01"), make_branch(store, "BR02")
    add_bill(db, store, br01, 100)
    add_bill(db, store, br01, 300)
    add_bill(db, store, br01, -50, refund=True)
    add_bill(db, store, br02, 1000, days_ago=2)
    add_bill(db, store, br02, 500, days_ago=9)  # last week
    make_user("owner@example.com", Role.STORE_ADMIN, store)
    owner = login_headers(client, "owner@example.com")

    body = client.get("/api/v1/home", headers=owner).json()

    assert body["today"] == {"sales": 350.0, "bills": 2, "average_bill": 200.0}
    assert body["this_week"]["sales"] == 1350.0
    assert body["last_week"]["sales"] == 500.0
    assert body["week_change_pct"] == 170.0
    assert body["actions"] == []  # no app has run yet

    staff = make_user("staff@example.com", Role.STAFF, store)
    db.add(UserBranchAccess(user_id=staff.id, branch_id=br01.id))
    db.commit()
    staff_headers = login_headers(client, "staff@example.com")

    mine = client.get("/api/v1/home", headers=staff_headers).json()
    assert mine["this_week"]["sales"] == 350.0  # only BR01
    other = client.get("/api/v1/home", params={"branch_id": str(br02.id)}, headers=staff_headers)
    assert other.status_code == 403


def test_home_never_shows_another_store(client, db, store, make_store, make_branch, make_user):
    add_bill(db, store, make_branch(store, "BR01"), 999)
    other = make_store("Other Mart")
    make_branch(other, "BR01")
    make_user("other@example.com", Role.STORE_ADMIN, other)

    body = client.get("/api/v1/home", headers=login_headers(client, "other@example.com")).json()

    assert body["today"]["sales"] == 0.0 and body["this_week"]["bills"] == 0
