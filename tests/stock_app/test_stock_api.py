"""Stock: runs, results, settings, feature switches, isolation, storage caps, nightly job.

These tests use the database (slow on Neon), so each one checks several things.
"""

import pytest
from sqlalchemy import func, select

from core.backend.access import AccessDenied
from core.backend.app_state import mark_stale
from core.backend.models import (
    Role,
    StoreAppState,
    StoreFeature,
    User,
    UserAppAccess,
    UserBranchAccess,
)
from stock_app.backend import service
from stock_app.backend import tools as assistant_tools
from stock_app.backend.jobs import nightly_forecasts
from stock_app.backend.models import Forecast, ForecastRun, ReorderItem
from stock_app.backend.series import load_series
from tests.helpers import login_headers
from tests.stock_app.conftest import DAYS, add_stock_sales

BASE = "/api/v1/stock"


@pytest.fixture
def owner(client, stock_store):
    return login_headers(client, "owner@stock.pk")


def run_now(client, headers):
    response = client.post(f"{BASE}/runs", headers=headers)
    assert response.status_code == 202, response.text
    # TestClient runs the background task before returning.
    return client.get(f"{BASE}/runs/latest", headers=headers).json()


def by_name(rows, name):
    return next(r for r in rows if r["product"]["name"] == name)


def test_series_from_the_database(db, stock_store):
    series = load_series(db, stock_store["store"])
    br01 = str(stock_store["branches"][0].id)
    milk = str(stock_store["items"]["Milk"].id)
    row = series.keys.index((br01, milk))

    assert series.qty.shape[1] == DAYS
    assert series.qty[row, -1] == 9  # 10 sold, 1 refunded on the last day
    assert series.qty[row, :-1].tolist() == [10] * (DAYS - 1)
    tea = series.keys.index((br01, str(stock_store["items"]["Tea"].id)))
    assert series.qty[tea, : DAYS - 30].sum() == 0  # missing days are 0


def test_run_and_every_result(client, db, owner, stock_store):
    run = run_now(client, owner)
    assert run["status"] == "done", run
    assert run["metrics"]["series"] == 5  # Milk in 2 branches, Bread, Tea and Soap
    br01 = str(stock_store["branches"][0].id)

    summary = client.get(f"{BASE}/summary", headers=owner).json()
    assert summary["items_to_reorder"] >= 1
    assert summary["running_out_soon"] >= 1
    assert summary["dead_stock_value"] == 2000  # 40 soap x cost 50
    assert summary["data_up_to"] == "2026-11-29"

    reorder = client.get(f"{BASE}/reorder-list", headers=owner).json()
    milk = by_name(reorder["items"], "Milk")
    assert milk["branch"]["code"] == "BR01"
    assert milk["stock_on_hand"] == 6  # 25 counted, 20 sold after, 1 refunded
    assert milk["reorder_qty"] > 0 and "delivery takes 3 days" in milk["reason"]
    assert all(i["product"]["name"] != "Bread" for i in reorder["items"])  # enough bread
    every = client.get(f"{BASE}/reorder-list", params={"show_all": True}, headers=owner).json()
    assert every["total"] == 5
    home = client.get(f"{BASE}/reorder-list", params={"category": "Home"}, headers=owner).json()
    assert home["total"] == 0

    csv_file = client.get(f"{BASE}/reorder-list/export.csv", headers=owner)
    assert csv_file.status_code == 200 and "Reorder qty" in csv_file.text
    xlsx = client.get(f"{BASE}/reorder-list/export.xlsx", headers=owner)
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"

    alerts = client.get(f"{BASE}/alerts", headers=owner).json()
    assert [a["product"]["name"] for a in alerts] == ["Milk"]
    dead = client.get(f"{BASE}/dead-stock", headers=owner).json()
    soap = by_name(dead["items"], "Soap")
    assert soap["days_without_sales"] == DAYS - 1 and soap["money_stuck"] == 2000

    tea_id = str(stock_store["items"]["Tea"].id)
    forecast = client.get(
        f"{BASE}/forecast", params={"product_id": tea_id, "branch_id": br01}, headers=owner
    ).json()
    assert len(forecast["history"]) == 56 and len(forecast["forecast"]) == 30
    assert forecast["confidence"] == "low"  # only 30 days of history
    assert forecast["model"] in ("naive", "ets", "lightgbm")
    week = client.get(
        f"{BASE}/forecast", params={"product_id": tea_id, "days": 7}, headers=owner
    ).json()
    assert len(week["forecast"]) == 7

    velocity = client.get(f"{BASE}/velocity", headers=owner).json()
    assert velocity["items"][0]["product"]["name"] == "Milk"
    assert velocity["items"][0]["class"] == "fast"

    products = client.get(f"{BASE}/products", params={"search": "mil"}, headers=owner).json()
    assert [p["name"] for p in products] == ["Milk"]
    assert [b["code"] for b in client.get(f"{BASE}/branches", headers=owner).json()] == [
        "BR01",
        "BR02",
    ]


def test_order_settings_change_the_next_run(client, db, owner, stock_store):
    defaults = client.get(f"{BASE}/order-settings", headers=owner).json()
    assert (defaults["delivery_days"], defaults["safety_days"]) == (3, 2)

    milk = str(stock_store["items"]["Milk"].id)
    body = {
        "delivery_days": 5,
        "safety_days": 1,
        "rules": [
            {"level": "category", "category": "Bakery", "delivery_days": 60, "safety_days": 0},
            {"level": "product", "product_id": milk, "delivery_days": 1, "safety_qty": 0},
        ],
    }
    saved = client.put(f"{BASE}/order-settings", json=body, headers=owner)
    assert saved.status_code == 200, saved.text
    assert len(saved.json()["rules"]) == 2

    run_now(client, owner)
    items = client.get(f"{BASE}/reorder-list", params={"show_all": True}, headers=owner).json()
    milk_br01 = next(
        i
        for i in items["items"]
        if i["product"]["name"] == "Milk" and i["branch"]["code"] == "BR01"
    )
    assert milk_br01["delivery_days"] == 1 and milk_br01["safety_stock"] == 0
    bread = by_name(items["items"], "Bread")
    assert bread["delivery_days"] == 60 and bread["reorder_qty"] > 0  # 60 days > 192 / 4 days

    # Staff can read the settings but not change them.
    staff = _staff(db, stock_store)
    headers = login_headers(client, staff.email)
    assert client.get(f"{BASE}/order-settings", headers=headers).status_code == 200
    assert client.put(f"{BASE}/order-settings", json=body, headers=headers).status_code == 403


def _staff(db, stock_store, email="staff@stock.pk"):
    staff = User(
        email=email,
        full_name="Staff",
        password_hash=db.scalar(select(User.password_hash).where(User.email == "owner@stock.pk")),
        role=Role.STAFF,
        store_id=stock_store["store"].id,
    )
    db.add(staff)
    db.flush()
    db.add_all(
        [
            UserAppAccess(user_id=staff.id, app_key="stock"),
            UserBranchAccess(user_id=staff.id, branch_id=stock_store["branches"][1].id),
        ]
    )
    db.commit()
    return staff


def test_access_rules(client, db, owner, stock_store, make_user):
    run_now(client, owner)
    assert client.post(f"{BASE}/runs", headers=owner).status_code == 202
    service.create_run(db, stock_store["store"])
    db.commit()
    assert client.post(f"{BASE}/runs", headers=owner).status_code == 409  # one at a time

    # Staff with only BR02 see only BR02 rows, and get 403 for BR01.
    _staff(db, stock_store)
    headers = login_headers(client, "staff@stock.pk")
    rows = client.get(f"{BASE}/reorder-list", params={"show_all": True}, headers=headers).json()
    assert {i["branch"]["code"] for i in rows["items"]} == {"BR02"}
    br01 = str(stock_store["branches"][0].id)
    assert (
        client.get(f"{BASE}/alerts", params={"branch_id": br01}, headers=headers).status_code == 403
    )
    assert client.get(f"{BASE}/dead-stock", headers=headers).json()["items"] == []

    # Super Admin is not a store user.
    make_user("root@example.com", Role.SUPER_ADMIN)
    root = login_headers(client, "root@example.com")
    assert client.get(f"{BASE}/summary", headers=root).status_code == 403


FEATURE_ROUTES = [
    ("stock.forecast", "/products"),
    ("stock.reorder_list", "/reorder-list"),
    ("stock.reorder_list", "/reorder-list/export.csv"),
    ("stock.stockout_alerts", "/alerts"),
    ("stock.dead_stock", "/dead-stock"),
    ("stock.velocity", "/velocity"),
]


def test_feature_switch_off_gives_403(client, db, owner, stock_store):
    milk = str(stock_store["items"]["Milk"].id)
    routes = [*FEATURE_ROUTES, ("stock.forecast", f"/forecast?product_id={milk}")]
    for feature, path in routes:
        switch = StoreFeature(store_id=stock_store["store"].id, feature_key=feature, enabled=False)
        db.add(switch)
        db.commit()
        assert client.get(f"{BASE}{path}", headers=owner).status_code == 403, path
        db.delete(switch)
        db.commit()


def test_other_store_never_sees_these_results(client, db, owner, make_store, make_branch):
    run_now(client, owner)
    other = make_store("Other Mart")
    branch = make_branch(other, "BR01")
    db.add(
        User(
            email="other@example.com",
            full_name="Other",
            password_hash=db.scalar(
                select(User.password_hash).where(User.email == "owner@stock.pk")
            ),
            role=Role.STORE_ADMIN,
            store_id=other.id,
        )
    )
    db.commit()
    headers = login_headers(client, "other@example.com")

    assert client.get(f"{BASE}/runs", headers=headers).json() == []
    assert client.get(f"{BASE}/reorder-list", headers=headers).status_code == 404
    summary = client.get(f"{BASE}/summary", headers=headers).json()
    assert summary["latest_done"] is None and summary["data_up_to"] is None
    assert client.get(f"{BASE}/velocity", headers=headers).json()["items"] == []
    assert (
        client.get(
            f"{BASE}/reorder-list", params={"branch_id": str(branch.id)}, headers=owner
        ).status_code
        == 403
    )  # a branch of another store


def test_assistant_tools_and_storage_caps(client, db, owner, stock_store):
    run_now(client, owner)
    run_now(client, owner)
    for _ in range(3):
        run_now(client, owner)

    # Only the latest run's forecasts and reorder items are kept, and the last 3 runs.
    latest = service.latest_run(db, stock_store["store"].id)
    assert set(db.scalars(select(Forecast.run_id).distinct())) == {latest.id}
    assert set(db.scalars(select(ReorderItem.run_id).distinct())) == {latest.id}
    assert db.scalar(select(func.count()).select_from(ForecastRun)) == service.KEEP_RUNS
    assert db.scalar(select(func.count()).select_from(Forecast)) == 5 * 30

    user = db.scalar(select(User).where(User.email == "owner@stock.pk"))
    milk = str(stock_store["items"]["Milk"].id)
    assert assistant_tools.product_forecast(db, user, milk)["product"] == "Milk"
    assert len(assistant_tools.product_forecast(db, user, milk, days=7)["days"]) == 7
    assert assistant_tools.reorder_list(db, user)[0]["product"] == "Milk"
    assert assistant_tools.stock_out_soon(db, user)[0]["branch"] == "Main"
    assert assistant_tools.dead_stock(db, user)[0]["money_stuck"] == 2000

    db.add(StoreFeature(store_id=user.store_id, feature_key="stock.dead_stock", enabled=False))
    db.commit()
    with pytest.raises(AccessDenied):
        assistant_tools.dead_stock(db, user)


def test_nightly_job_reruns_only_stale_stores(db, stock_store, make_store, make_branch):
    fresh = make_store("Fresh Mart")
    add_stock_sales(db, fresh, [make_branch(fresh, "BR01")])
    mark_stale(db, stock_store["store"].id, reason="upload")
    db.commit()

    assert nightly_forecasts() == 1

    assert set(db.scalars(select(ForecastRun.store_id))) == {stock_store["store"].id}
    assert db.scalar(select(ForecastRun.trigger)) == "auto"
    state = db.get(StoreAppState, (stock_store["store"].id, "stock"))
    db.refresh(state)
    assert state.stale is False
