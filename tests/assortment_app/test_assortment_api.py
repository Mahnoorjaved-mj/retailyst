"""Assortment: runs, results, modes, feature switches, isolation, storage caps, scheduler."""

from datetime import date

import pytest
from sqlalchemy import func, select

from assortment_app.backend import service
from assortment_app.backend import tools as assistant_tools
from assortment_app.backend.baskets import Period, load_baskets
from assortment_app.backend.models import AssocItemset, AssocRule, AssocRun
from core.backend.access import AccessDenied
from core.backend.app_state import mark_stale
from core.backend.jobs.scheduler import rerun_stale_assortment
from core.backend.models import (
    Role,
    StoreAppState,
    StoreFeature,
    User,
    UserAppAccess,
    UserBranchAccess,
)
from tests.assortment_app.conftest import add_sales
from tests.helpers import login_headers

BASE = "/api/v1/assortment"


@pytest.fixture
def owner(client, pattern_store):
    return login_headers(client, "owner@pattern.pk")


def run_now(client, headers, **body):
    response = client.post(f"{BASE}/runs", json={"period": "365d", **body}, headers=headers)
    assert response.status_code == 202, response.text
    # TestClient runs the background task before returning.
    return client.get(f"{BASE}/runs/latest", headers=headers).json()


def rule_texts(client, headers, **params) -> list[str]:
    body = client.get(f"{BASE}/rules", params=params, headers=headers).json()
    return [r["text"] for r in body["items"]]


# ---------- Runs and results ----------


def test_run_finds_the_known_pairs(client, owner):
    run = run_now(client, owner)

    assert run["status"] == "done"
    assert run["bills_used"] == 700  # the 20 refund bills are not counted
    texts = rule_texts(client, owner, page_size=200)
    assert any("bills with Tea also have Sugar" in t for t in texts)
    assert any("bills with Chips also have Cola" in t for t in texts)


def test_tea_to_sugar_numbers(client, owner):
    run_now(client, owner)
    rules = client.get(f"{BASE}/rules", params={"page_size": 200}, headers=owner).json()["items"]
    tea_sugar = next(
        r
        for r in rules
        if [p["name"] for p in r["antecedent"]] == ["Tea"]
        and [p["name"] for p in r["consequent"]] == ["Sugar"]
    )
    assert tea_sugar["support"] == pytest.approx(0.5)
    assert tea_sugar["confidence"] == pytest.approx(1.0)
    assert tea_sugar["lift"] == pytest.approx(2.0)
    assert tea_sugar["bills_count"] == 350


def test_refund_lines_are_left_out_of_baskets(db, pattern_store):
    store = pattern_store["store"]
    baskets = load_baskets(db, store, Period(start=date(2026, 1, 1), end=date(2026, 12, 31)))
    assert len(baskets) == 700


def test_not_enough_data_below_the_bill_limit(client, db, make_store, make_branch, make_user):
    store = make_store("Tiny Mart")
    add_sales(db, store, [make_branch(store, "BR01")], n_bills=100, refunds=0)
    make_user("tiny@example.com", Role.STORE_ADMIN, store)
    headers = login_headers(client, "tiny@example.com")

    run = run_now(client, headers)

    assert run["status"] == "not_enough_data"
    assert client.get(f"{BASE}/rules", headers=headers).status_code == 404


def test_modes_apply_their_thresholds(client, owner):
    run_now(client, owner)
    every = client.get(f"{BASE}/rules", params={"mode": "all"}, headers=owner).json()["items"]
    strong = client.get(f"{BASE}/rules", params={"mode": "strong"}, headers=owner).json()["items"]

    assert len(strong) <= len(every)
    for rule in strong:
        assert rule["support"] >= 0.02 and rule["confidence"] >= 0.5 and rule["lift"] >= 1.5


def test_expert_mode_needs_three_values(client, owner):
    bad = client.post(f"{BASE}/runs", json={"mode": "expert", "min_support": 0.1}, headers=owner)
    assert bad.status_code == 422
    run = run_now(client, owner, mode="expert", min_support=0.3, min_confidence=0.9, min_lift=1.5)
    assert run["status"] == "done" and run["min_support"] == 0.3


def test_recommendations_bundles_and_shelf(client, owner, pattern_store):
    run_now(client, owner)
    tea = pattern_store["items"]["Tea"]

    recs = client.get(f"{BASE}/recommendations", params={"product_id": str(tea.id)}, headers=owner)
    assert [r["consequent"][0]["name"] for r in recs.json()["items"]][:1] == ["Sugar"]

    bundles = client.get(f"{BASE}/bundles", headers=owner).json()
    assert {"Tea", "Sugar"} in [{p["name"] for p in b["products"]} for b in bundles]

    shelf = client.get(f"{BASE}/shelf-suggestions", headers=owner).json()
    assert any(s["product"]["name"] in ("Tea", "Sugar") for s in shelf)
    assert all(s["product"]["category"] != s["place_near"]["category"] for s in shelf)


def test_branch_comparison_and_seasonal(client, owner):
    run_now(client, owner)

    compare = client.get(f"{BASE}/branch-comparison", headers=owner).json()
    assert [b["code"] for b in compare["branches"]] == ["BR01", "BR02"]
    assert compare["pairs"]

    seasonal = client.get(f"{BASE}/seasonal", headers=owner).json()
    assert seasonal["enough_months"] is True
    assert seasonal["months"][:2] == ["2026-10", "2026-11"]


def test_export_csv_and_excel(client, owner):
    run_now(client, owner)
    csv_file = client.get(f"{BASE}/rules/export.csv", headers=owner)
    assert csv_file.status_code == 200 and "If bought" in csv_file.text
    xlsx = client.get(f"{BASE}/rules/export.xlsx", headers=owner)
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"  # xlsx is a zip file


def test_one_run_at_a_time(client, db, owner, pattern_store):
    service.create_run(db, pattern_store["store"])
    db.commit()

    busy = client.post(f"{BASE}/runs", json={}, headers=owner)

    assert busy.status_code == 409


# ---------- Access ----------

FEATURE_ROUTES = [
    ("assortment.bought_together", "/rules"),
    ("assortment.recommendations", "/products"),
    ("assortment.bundles", "/bundles"),
    ("assortment.shelf_suggestions", "/shelf-suggestions"),
    ("assortment.branch_comparison", "/branch-comparison"),
    ("assortment.seasonal_view", "/seasonal"),
]


@pytest.mark.parametrize(("feature", "path"), FEATURE_ROUTES)
def test_feature_switch_off_gives_403(client, db, owner, pattern_store, feature, path):
    db.add(StoreFeature(store_id=pattern_store["store"].id, feature_key=feature, enabled=False))
    db.commit()
    assert client.get(f"{BASE}{path}", headers=owner).status_code == 403


def test_other_store_never_sees_these_results(client, owner, make_store, make_user):
    run_now(client, owner)
    other = make_store("Other Mart")
    make_user("other@example.com", Role.STORE_ADMIN, other)
    headers = login_headers(client, "other@example.com")

    assert client.get(f"{BASE}/runs", headers=headers).json() == []
    assert client.get(f"{BASE}/rules", headers=headers).status_code == 404
    assert client.get(f"{BASE}/summary", headers=headers).json()["latest_done"] is None


def test_staff_sees_only_their_branches(client, db, owner, pattern_store, make_user):
    run_now(client, owner)
    staff = make_user("staff@pattern.pk", Role.STAFF, pattern_store["store"])
    br01 = pattern_store["branches"][0]
    db.add_all(
        [
            UserAppAccess(user_id=staff.id, app_key="assortment"),
            UserBranchAccess(user_id=staff.id, branch_id=br01.id),
        ]
    )
    db.commit()
    headers = login_headers(client, "staff@pattern.pk")

    compare = client.get(f"{BASE}/branch-comparison", headers=headers).json()
    assert [b["code"] for b in compare["branches"]] == ["BR01"]
    other_branch = pattern_store["branches"][1].id
    denied = client.get(f"{BASE}/rules", params={"branch_id": str(other_branch)}, headers=headers)
    assert denied.status_code == 403


def test_assistant_tools_return_plain_data_and_check_access(db, client, owner, pattern_store):
    run_now(client, owner)
    user = db.scalar(select(User).where(User.email == "owner@pattern.pk"))
    tea = str(pattern_store["items"]["Tea"].id)

    assert assistant_tools.bought_together(db, user, tea)[0]["product"] == "Sugar"
    assert assistant_tools.top_pairs(db, user, limit=2)
    assert assistant_tools.top_bundles(db, user, limit=1)[0]["products"]

    db.add(StoreFeature(store_id=user.store_id, feature_key="assortment.bundles", enabled=False))
    db.commit()
    with pytest.raises(AccessDenied):
        assistant_tools.top_bundles(db, user)


# ---------- Storage caps, stale flag, scheduler ----------


def test_storage_caps(client, db, owner, pattern_store, monkeypatch):
    monkeypatch.setattr(service, "MAX_RULES", 3)
    monkeypatch.setattr(service, "MAX_ITEMSETS", 2)
    run = run_now(client, owner)

    assert db.scalar(select(func.count()).select_from(AssocRule)) <= 3
    assert db.scalar(select(func.count()).select_from(AssocItemset)) <= 2
    assert run["rules_found"] > 3  # found more than we keep

    for _ in range(3):
        run_now(client, owner)
    runs = db.scalar(select(func.count()).select_from(AssocRun))
    assert runs == service.KEEP_RUNS


def test_run_clears_the_stale_flag(client, db, owner, pattern_store):
    store = pattern_store["store"]
    mark_stale(db, store.id, reason="upload")
    db.commit()

    run_now(client, owner)

    state = db.get(StoreAppState, (store.id, "assortment"))
    db.refresh(state)
    assert state.stale is False


def test_scheduler_reruns_only_stale_stores(db, pattern_store, make_store, make_branch):
    fresh = make_store("Fresh Mart")
    add_sales(db, fresh, [make_branch(fresh, "BR01")])
    mark_stale(db, pattern_store["store"].id, reason="webhook")
    db.commit()

    assert rerun_stale_assortment() == 1

    store_ids = set(db.scalars(select(AssocRun.store_id)))
    assert store_ids == {pattern_store["store"].id}
    assert db.scalar(select(AssocRun.trigger)) == "auto"
