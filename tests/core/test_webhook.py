"""POS ingest: signatures, replay, keys, duplicates, refunds, limits, queue, status, isolation."""

import importlib.util
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from core.backend import webhook as webhook_module
from core.backend.config import settings
from core.backend.datahub.models import Bill, BillLine
from core.backend.models import Role, StoreAppState, WebhookEvent
from core.backend.webhook import key_secret, process_waiting_events, sign
from tests.helpers import login_headers

URL = "/api/v1/ingest/sales"
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def webhook_on(monkeypatch):
    monkeypatch.setattr(settings, "webhook_signing_secret", "test-master-secret-for-webhooks")


@pytest.fixture
def shop(make_store, make_branch, make_user):
    store = make_store("Webhook Mart")
    make_branch(store, "BR01")
    make_user("owner@example.com", Role.STORE_ADMIN, store)
    return store


@pytest.fixture
def owner(client, shop):
    return login_headers(client, "owner@example.com")


@pytest.fixture
def key(client, owner):
    response = client.post("/api/v1/store/webhook/rotate", headers=owner)
    assert response.status_code == 201, response.text
    return response.json()


def bill(bill_no="B-1", qty=2, price=100, sold_at="2026-10-05T14:30:00+05:00", **extra):
    return {
        "branch_code": "BR01",
        "bill_no": bill_no,
        "sold_at": sold_at,
        "lines": [{"sku": "SKU-1", "product": "Milk", "qty": qty, "unit_price": price}],
        **extra,
    }


def post(client, key, bills, timestamp=None, secret=None, body=None, key_id=None):
    body = body if body is not None else json.dumps({"bills": bills}).encode()
    timestamp = timestamp or str(int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "X-Retailyst-Key-Id": key_id or key["key_id"],
        "X-Retailyst-Timestamp": timestamp,
        "X-Retailyst-Signature": sign(secret or key["secret"], timestamp, body),
    }
    return client.post(URL, content=body, headers=headers)


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def events(client, owner) -> list[dict]:
    return client.get("/api/v1/store/webhook/events", headers=owner).json()


# ---------- Signature and keys ----------


def test_good_signature_queues_and_loads_the_bill(client, db, key, owner):
    response = post(client, key, [bill()])

    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    # TestClient runs the background task before returning, so the bill is loaded now.
    saved = db.scalar(select(Bill))
    assert saved.source == "webhook" and saved.upload_id is None
    assert str(saved.total) == "200.00"
    assert saved.sold_at.isoformat().startswith("2026-10-05T09:30")  # 14:30 +05:00 in UTC
    event = events(client, owner)[0]
    assert (event["status"], event["accepted"]) == ("done", 1)


def test_wrong_signature_is_401(client, db, key):
    assert post(client, key, [bill()], secret="not-the-secret").status_code == 401
    assert count(db, WebhookEvent) == 0


def test_body_changed_after_signing_is_401(client, key):
    body = json.dumps({"bills": [bill()]}).encode()
    timestamp = str(int(time.time()))
    headers = {
        "X-Retailyst-Key-Id": key["key_id"],
        "X-Retailyst-Timestamp": timestamp,
        "X-Retailyst-Signature": sign(key["secret"], timestamp, body),
    }
    tampered = body.replace(b'"qty": 2', b'"qty": 9')
    assert client.post(URL, content=tampered, headers=headers).status_code == 401


def test_old_timestamp_is_rejected(client, key):
    response = post(client, key, [bill()], timestamp=str(int(time.time()) - 3600))
    assert response.status_code == 401
    assert "too old" in response.json()["detail"]


def test_missing_or_unknown_key_id_is_401(client, key):
    assert client.post(URL, content=b"{}").status_code == 401
    assert post(client, key, [bill()], key_id="whk_unknown").status_code == 401


def test_rotated_key_stops_the_old_one(client, owner, key):
    new_key = client.post("/api/v1/store/webhook/rotate", headers=owner).json()

    assert post(client, key, [bill("B-1")]).status_code == 401
    assert post(client, new_key, [bill("B-2")]).status_code == 202
    assert new_key["secret"] == key_secret(new_key["key_id"])


def test_revoke_turns_the_webhook_off(client, owner, key):
    assert client.post("/api/v1/store/webhook/revoke", headers=owner).status_code == 200
    assert post(client, key, [bill()]).status_code == 401


# ---------- Bills ----------


def test_same_bill_again_returns_200_duplicate(client, db, key):
    post(client, key, [bill()])

    again = post(client, key, [bill()])

    assert again.status_code == 200
    assert again.json()["duplicate"] is True
    assert count(db, Bill) == 1 and count(db, BillLine) == 1


def test_batch_with_some_duplicates_loads_only_new_bills(client, db, key):
    post(client, key, [bill("B-1")])

    response = post(client, key, [bill("B-1"), bill("B-2")])

    assert response.status_code == 202
    assert response.json()["duplicate_bills"] == ["B-1"]
    assert count(db, Bill) == 2


def test_refund_bill_is_accepted(client, db, key):
    post(client, key, [bill("R-1", qty=-1, is_refund=True)])

    refund = db.scalar(select(Bill).where(Bill.bill_no == "R-1"))
    assert refund.is_refund is True and str(refund.total) == "-100.00"


def test_bad_bills_are_rejected_with_reasons(client, db, key, owner):
    post(
        client,
        key,
        [
            bill("OK-1"),
            bill("BAD-QTY", qty=0),
            bill("BAD-PRICE", price=-5),
            {**bill("BAD-BRANCH"), "branch_code": "BR99"},
            bill("FUTURE", sold_at="2099-01-01T10:00:00+05:00"),
            bill("NO-REFUND-FLAG", qty=-1),
        ],
    )

    event = events(client, owner)[0]
    assert (event["status"], event["accepted"]) == ("rejected", 1)
    reasons = {r["bill_no"]: " ".join(r["reasons"]) for r in event["rejected"]}
    assert "Quantity is zero" in reasons["BAD-QTY"]
    assert "Price is negative" in reasons["BAD-PRICE"]
    assert "BR99" in reasons["BAD-BRANCH"]
    assert "in the future" in reasons["FUTURE"]
    assert "refund" in reasons["NO-REFUND-FLAG"]
    assert count(db, Bill) == 1


def test_wrong_shape_is_422(client, key):
    assert post(client, key, [{"bill_no": "X"}]).status_code == 422


# ---------- Limits and errors ----------


def test_body_too_large_is_413(client, key, monkeypatch):
    monkeypatch.setattr(settings, "webhook_max_body_bytes", 100)
    assert post(client, key, [bill(), bill("B-2")]).status_code == 413


def test_rate_limit_per_store(client, key, monkeypatch):
    monkeypatch.setattr(settings, "webhook_rate_per_minute", 2)
    assert post(client, key, [bill("B-1")]).status_code == 202
    assert post(client, key, [bill("B-2")]).status_code == 202
    third = post(client, key, [bill("B-3")])
    assert third.status_code == 429
    assert third.headers["Retry-After"] == "60"


def test_suspended_store_is_403(client, db, key, shop):
    shop.status = "suspended"
    db.merge(shop)
    db.commit()
    assert post(client, key, [bill()]).status_code == 403


def test_webhook_off_without_master_secret(client, key, monkeypatch):
    monkeypatch.setattr(settings, "webhook_signing_secret", None)
    assert post(client, key, [bill()]).status_code == 503


def test_failed_event_keeps_the_error_and_can_be_retried(client, db, key, owner, monkeypatch):
    real_ingest = webhook_module.ingest

    def broken(*args, **kwargs):
        raise RuntimeError("database went away")

    monkeypatch.setattr(webhook_module, "ingest", broken)
    post(client, key, [bill()])
    failed = events(client, owner)[0]
    assert failed["status"] == "failed" and "database went away" in failed["error"]

    monkeypatch.setattr(webhook_module, "ingest", real_ingest)
    retry = client.post(f"/api/v1/store/webhook/events/{failed['id']}/retry", headers=owner)

    assert retry.status_code == 202
    assert events(client, owner)[0]["status"] == "done"
    assert count(db, Bill) == 1


def test_scheduler_safety_net_loads_waiting_events(client, db, key, shop):
    event = WebhookEvent(
        store_id=shop.id,
        key_id=key["key_id"],
        payload={"test": False, "bills": [bill("LATE-1")]},
        bills_count=1,
        is_test=False,
        status="queued",
        attempts=0,
        accepted=0,
        duplicates=0,
        rejected=[],
        received_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    db.add(event)
    db.commit()

    assert process_waiting_events() == 1
    assert db.scalar(select(Bill.bill_no)) == "LATE-1"


# ---------- Status page, test sale, stale flag ----------


def test_status_and_test_sale(client, db, key, owner):
    before = client.get("/api/v1/store/webhook", headers=owner).json()
    assert before["connected"] is False and before["key"]["key_id"] == key["key_id"]

    test = client.post("/api/v1/store/webhook/test", headers=owner).json()
    assert test["test"] is True and test["accepted"] == 1
    assert count(db, Bill) == 0  # a test sale is never saved

    post(client, key, [bill()])
    after = client.get("/api/v1/store/webhook", headers=owner).json()
    assert after["connected"] is True and after["last_sale_at"]
    assert after["events_today"] >= 1


def test_new_sales_mark_assortment_stale(client, db, key, shop):
    post(client, key, [bill()])

    state = db.get(StoreAppState, (shop.id, "assortment"))
    assert state.stale is True and state.stale_reason == "webhook"


# ---------- Isolation and permissions ----------


def test_key_of_store_a_only_writes_to_store_a(client, db, key, shop, make_store, make_branch):
    make_branch(make_store("Other Mart"), "BR01")

    post(client, key, [bill()])

    assert db.scalar(select(Bill.store_id)) == shop.id


def test_store_b_cannot_see_or_retry_store_a_events(client, key, make_store, make_user, owner):
    post(client, key, [bill()])
    event_id = events(client, owner)[0]["id"]
    other = make_store("Other Mart")
    make_user("other@example.com", Role.STORE_ADMIN, other)
    other_headers = login_headers(client, "other@example.com")

    assert client.get("/api/v1/store/webhook/events", headers=other_headers).json() == []
    retry = client.post(f"/api/v1/store/webhook/events/{event_id}/retry", headers=other_headers)
    assert retry.status_code == 404


def test_staff_cannot_manage_the_webhook(client, shop, make_user):
    make_user("staff@example.com", Role.STAFF, shop)
    staff = login_headers(client, "staff@example.com")
    assert client.get("/api/v1/store/webhook", headers=staff).status_code == 403
    assert client.post("/api/v1/store/webhook/rotate", headers=staff).status_code == 403


def test_simulator_signs_like_the_server():
    spec = importlib.util.spec_from_file_location("pos_simulator", ROOT / "tools/pos_simulator.py")
    simulator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(simulator)
    assert simulator.sign("s3cret", "1700000000", b"{}") == sign("s3cret", "1700000000", b"{}")
