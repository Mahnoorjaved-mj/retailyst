"""Pricing API: runs, margins, cost alerts, elasticity, suggestions, rules, access and isolation.

Neon is far away, so each test does several checks on one fixture store.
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
    UserPermission,
)
from pricing_app.backend import tools as assistant_tools
from pricing_app.backend.jobs import rerun_stale_pricing
from pricing_app.backend.models import PriceSuggestion, PricingRun
from tests.helpers import login_headers

BASE = "/api/v1/pricing"


@pytest.fixture
def owner(client, price_store):
    return login_headers(client, "owner@price.pk")


def run_now(client, headers):
    response = client.post(f"{BASE}/runs", headers=headers)
    assert response.status_code == 202, response.text
    # TestClient runs the background task before returning.
    return client.get(f"{BASE}/runs/latest", headers=headers).json()


def by_name(items: list[dict]) -> dict[str, dict]:
    return {i["product"]["name"]: i for i in items}


def test_run_makes_elasticities_suggestions_and_alerts(client, owner, price_store):
    run = run_now(client, owner)
    assert run["status"] == "done", run
    assert run["products_used"] == 3  # Rice has no estimate (no own estimate in Grocery)

    sens = by_name(client.get(f"{BASE}/elasticity", headers=owner).json()["items"])
    assert sens["Biscuit"]["source"] == "own"
    assert sens["Biscuit"]["value"] == pytest.approx(-1.8, abs=0.02)
    assert sens["Biscuit"]["r2"] == pytest.approx(1.0, abs=0.01)
    assert sens["Chips"]["source"] == "category"
    assert sens["Chips"]["value"] == pytest.approx(sens["Biscuit"]["value"])
    assert sens["Tea"]["value"] == pytest.approx(-0.5, abs=0.02)
    assert "Rice" not in sens

    biscuit = price_store["items"]["Biscuit"]
    chart = client.get(
        f"{BASE}/elasticity", params={"product_id": str(biscuit.id)}, headers=owner
    ).json()
    assert len(chart["points"]) == 20
    assert chart["elasticity"]["source"] == "own"

    items = by_name(client.get(f"{BASE}/suggestions", headers=owner).json()["items"])
    # Elastic: the best price (cost 60 -> 135 net, 159.30 with tax) is capped at +10%.
    assert items["Biscuit"]["current_price"] == 100
    assert items["Biscuit"]["suggested_price"] == 110
    assert "max change" in items["Biscuit"]["reason"]
    # Inelastic: +3%.
    assert items["Tea"]["suggested_price"] == 515
    assert items["Tea"]["expected_profit_change"] > 0
    assert items["Chips"]["elasticity_source"] == "category"
    assert "Rice" not in items

    alerts = client.get(f"{BASE}/cost-alerts", headers=owner).json()
    assert len(alerts) == 1
    tea_alert = alerts[0]
    assert (tea_alert["old_cost"], tea_alert["new_cost"]) == (280, 300)
    assert tea_alert["price_to_keep_margin"] == pytest.approx(535.71)
    resolved = client.post(f"{BASE}/cost-alerts/{tea_alert['id']}/resolve", headers=owner)
    assert resolved.json()["resolved_at"] is not None
    assert client.get(f"{BASE}/cost-alerts", headers=owner).json() == []

    summary = client.get(f"{BASE}/summary", headers=owner).json()
    assert summary["suggestions_waiting"] == 3
    assert summary["open_cost_alerts"] == 0
    assert summary["latest_done"]["id"] == run["id"]
    assert summary["stale"] is False


def test_margins_follow_the_tax_mode(client, db, owner, price_store):
    margins = by_name_rows(client.get(f"{BASE}/margins", headers=owner).json()["items"])
    # Rice: 200 with 18% tax inside = 169.49 net; cost 150 -> 11.5%.
    assert margins["Rice"]["margin_pct"] == pytest.approx(11.5, abs=0.01)
    assert margins["Rice"]["status"] == "ok"

    rules = {"min_margin_pct": 15, "max_change_pct": 10, "rounding": "none", "max_prices": []}
    assert client.put(f"{BASE}/rules", json=rules, headers=owner).status_code == 200
    low = client.get(f"{BASE}/margins", params={"low_only": True}, headers=owner).json()
    assert [r["name"] for r in low["items"]] == ["Rice"]

    store = price_store["store"]
    store.tax_mode = "exclusive"
    db.commit()
    margins = by_name_rows(client.get(f"{BASE}/margins", headers=owner).json()["items"])
    assert margins["Rice"]["margin_pct"] == pytest.approx(25.0)
    categories = {
        c["category"]: c for c in client.get(f"{BASE}/margins/categories", headers=owner).json()
    }
    assert set(categories) == {"Snacks", "Drinks", "Grocery"}
    assert categories["Grocery"]["margin_pct"] == pytest.approx(25.0)


def by_name_rows(items: list[dict]) -> dict[str, dict]:
    return {i["name"]: i for i in items}


def test_accept_reject_bulk_and_export(client, db, owner, price_store):
    run_now(client, owner)
    items = by_name(client.get(f"{BASE}/suggestions", headers=owner).json()["items"])
    tea, biscuit, chips = items["Tea"]["id"], items["Biscuit"]["id"], items["Chips"]["id"]

    accepted = client.post(f"{BASE}/suggestions/{tea}/accept", headers=owner).json()
    assert accepted["status"] == "accepted"
    assert client.post(f"{BASE}/suggestions/{chips}/reject", headers=owner).json()["status"] == (
        "rejected"
    )
    bulk = client.post(
        f"{BASE}/suggestions/bulk",
        json={"ids": [biscuit, chips], "action": "accept"},
        headers=owner,
    ).json()
    assert bulk == {"changed": 2, "skipped": 0}

    export = client.get(f"{BASE}/suggestions/export.csv", headers=owner)
    assert export.status_code == 200
    text = export.text.lstrip("﻿")
    assert text.splitlines()[0] == "SKU,Product,Old price,New price"
    assert "SKU-TEA,Tea,500.0,515.0" in text
    assert len(text.strip().splitlines()) == 4
    statuses = client.get(f"{BASE}/suggestions", params={"status": "exported"}, headers=owner)
    assert statuses.json()["total"] == 3
    # Exported prices cannot change any more, and a second export is empty unless asked.
    assert client.post(f"{BASE}/suggestions/{tea}/reject", headers=owner).status_code == 409
    again = client.get(f"{BASE}/suggestions/export.csv", headers=owner).text.lstrip("﻿")
    assert len(again.strip().splitlines()) == 1
    xlsx = client.get(
        f"{BASE}/suggestions/export.xlsx", params={"include_exported": True}, headers=owner
    )
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"

    # Exported suggestions stay when old runs are deleted (only the last 3 runs are kept).
    for _ in range(3):
        run_now(client, owner)
    assert db.scalar(select(func.count()).select_from(PricingRun)) == 3
    kept = db.scalars(select(PriceSuggestion).where(PriceSuggestion.status == "exported")).all()
    assert len(kept) == 3 and all(s.run_id is None for s in kept)


def test_one_run_at_a_time(client, db, owner, price_store):
    db.add(PricingRun(store_id=price_store["store"].id, status="running", trigger="manual"))
    db.commit()
    response = client.post(f"{BASE}/runs", headers=owner)
    assert response.status_code == 409


def test_rules_need_a_store_admin_and_approving_needs_permission(
    client, db, owner, price_store, make_user
):
    store = price_store["store"]
    staff = make_user("staff@price.pk", Role.STAFF, store)
    db.add(UserAppAccess(user_id=staff.id, app_key="pricing"))
    db.commit()
    staff_headers = login_headers(client, "staff@price.pk")

    rules = client.get(f"{BASE}/rules", headers=staff_headers).json()
    assert rules["can_edit"] is False
    assert rules["tax_mode"] == "inclusive"
    assert rules["gst_rate_pct"] == pytest.approx(18)
    body = {"min_margin_pct": 12, "max_change_pct": 8, "rounding": "end_9", "max_prices": []}
    assert client.put(f"{BASE}/rules", json=body, headers=staff_headers).status_code == 403

    biscuit = price_store["items"]["Biscuit"]
    body["max_prices"] = [{"product_id": str(biscuit.id), "max_price": 104}]
    saved = client.put(f"{BASE}/rules", json=body, headers=owner).json()
    assert saved["rounding"] == "end_9"
    assert saved["max_prices"][0]["name"] == "Biscuit"
    bad = {**body, "max_change_pct": 0}
    assert client.put(f"{BASE}/rules", json=bad, headers=owner).status_code == 422

    run_now(client, owner)
    items = by_name(client.get(f"{BASE}/suggestions", headers=staff_headers).json()["items"])
    # Biscuit: max change 8% (108), then the max price 104, then "ends in 9" inside the
    # allowed range -> 99, a price cut that earns less, so there is no suggestion.
    assert "Biscuit" not in items
    # Tea: +3% = 515, rounded to the nearest price ending in 9.
    assert items["Tea"]["suggested_price"] == 519
    denied = client.post(f"{BASE}/suggestions/{items['Tea']['id']}/accept", headers=staff_headers)
    assert denied.status_code == 403
    db.add(UserPermission(user_id=staff.id, can_approve=True))
    db.commit()
    allowed = client.post(f"{BASE}/suggestions/{items['Tea']['id']}/accept", headers=staff_headers)
    assert allowed.status_code == 200


def test_feature_switches_give_403(client, db, owner, price_store):
    store_id = price_store["store"].id
    cases = [
        ("pricing.margin_view", "/margins"),
        ("pricing.cost_alerts", "/cost-alerts"),
        ("pricing.price_sensitivity", "/elasticity"),
        ("pricing.suggestions", "/suggestions"),
        ("pricing.suggestions", "/rules"),
    ]
    for feature, path in cases:
        row = StoreFeature(store_id=store_id, feature_key=feature, enabled=False)
        db.add(row)
        db.commit()
        assert client.get(f"{BASE}{path}", headers=owner).status_code == 403, path
        db.delete(row)
        db.commit()
    summary = client.get(f"{BASE}/summary", headers=owner)
    assert summary.status_code == 200


def test_other_store_never_sees_this_data(client, owner, price_store, make_store, make_user):
    run_now(client, owner)
    tea_id = by_name(client.get(f"{BASE}/suggestions", headers=owner).json()["items"])["Tea"]["id"]
    other = make_store("Other Mart")
    make_user("owner@other.pk", Role.STORE_ADMIN, other)
    headers = login_headers(client, "owner@other.pk")

    assert client.get(f"{BASE}/suggestions", headers=headers).json()["items"] == []
    assert client.get(f"{BASE}/margins", headers=headers).json()["items"] == []
    assert client.get(f"{BASE}/cost-alerts", headers=headers).json() == []
    assert client.get(f"{BASE}/products", headers=headers).json() == []
    assert client.post(f"{BASE}/suggestions/{tea_id}/accept", headers=headers).status_code == 404
    biscuit = price_store["items"]["Biscuit"]
    chart = client.get(
        f"{BASE}/elasticity", params={"product_id": str(biscuit.id)}, headers=headers
    )
    assert chart.status_code == 404
    bulk = client.post(
        f"{BASE}/suggestions/bulk", json={"ids": [tea_id], "action": "reject"}, headers=headers
    )
    assert bulk.json() == {"changed": 0, "skipped": 1}


def test_scheduler_and_assistant_tools(client, db, owner, price_store):
    store = price_store["store"]
    mark_stale(db, store.id, "upload")
    db.commit()
    assert rerun_stale_pricing() == 1
    db.expire_all()
    assert db.get(StoreAppState, (store.id, "pricing")).stale is False

    user = db.scalar(select(User).where(User.email == "owner@price.pk"))
    suggestions = assistant_tools.price_suggestions(db, user)
    assert {s["product"] for s in suggestions} == {"Biscuit", "Chips", "Tea"}
    assert isinstance(suggestions[0]["suggested_price"], float)
    increases = assistant_tools.cost_increases(db, user, days=3650)
    assert increases[0]["product"] == "Tea"
    assert assistant_tools.margins(db, user, category="Grocery")[0]["product"] == "Rice"
    assert assistant_tools.low_margin_products(db, user) == []

    db.add(StoreFeature(store_id=store.id, feature_key="pricing.suggestions", enabled=False))
    db.commit()
    with pytest.raises(AccessDenied):
        assistant_tools.price_suggestions(db, user)
