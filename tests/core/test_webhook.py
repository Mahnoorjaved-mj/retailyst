"""POS webhook: signatures, replay protection, duplicate bills, checks, keys, isolation."""

import importlib.util
import json
import time
from pathlib import Path

import pytest
from sqlalchemy import func, select

from core.backend.config import settings
from core.backend.datahub.models import Bill, BillLine
from core.backend.models import Role
from core.backend.webhook import key_secret, sign
from tests.helpers import login_headers

URL = "/api/v1/webhooks/pos/sales"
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
def key(client, shop):
    headers = login_headers(client, "owner@example.com")
    response = client.post("/api/v1/store/webhook-keys", json={"label": "Till 1"}, headers=headers)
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


def post(client, key, bills, timestamp=None, secret=None):
    body = json.dumps({"bills": bills}).encode()
    timestamp = timestamp or str(int(time.time()))
    signature = sign(secret or key["secret"], timestamp, body)
    headers = {
        "Content-Type": "application/json",
        "X-Retailyst-Key": key["key_id"],
        "X-Retailyst-Timestamp": timestamp,
        "X-Retailyst-Signature": signature,
    }
    return client.post(URL, content=body, headers=headers)


def bill_count(db) -> int:
    return db.scalar(select(func.count()).select_from(Bill))


def test_signed_request_saves_the_bill(client, db, key):
    response = post(client, key, [bill()])

    assert response.status_code == 200, response.text
    assert response.json() == {"received": 1, "accepted": 1, "duplicates": 0, "rejected": []}
    saved = db.scalar(select(Bill))
    assert saved.source == "webhook" and saved.upload_id is None
    assert str(saved.total) == "200.00"
    assert saved.sold_at.isoformat().startswith("2026-10-05T09:30")  # 14:30 +05:00 in UTC


def test_same_bill_twice_is_saved_once(client, db, key):
    post(client, key, [bill()])

    again = post(client, key, [bill(), bill("B-2")])

    assert again.json()["accepted"] == 1
    assert again.json()["duplicates"] == 1
    assert bill_count(db) == 2
    assert db.scalar(select(func.count()).select_from(BillLine)) == 2


def test_wrong_signature_is_401(client, db, key):
    response = post(client, key, [bill()], secret="not-the-secret")
    assert response.status_code == 401
    assert bill_count(db) == 0


def test_body_changed_after_signing_is_401(client, key):
    body = json.dumps({"bills": [bill()]}).encode()
    timestamp = str(int(time.time()))
    headers = {
        "X-Retailyst-Key": key["key_id"],
        "X-Retailyst-Timestamp": timestamp,
        "X-Retailyst-Signature": sign(key["secret"], timestamp, body),
    }
    tampered = body.replace(b'"qty": 2', b'"qty": 9')
    assert client.post(URL, content=tampered, headers=headers).status_code == 401


def test_old_timestamp_is_rejected(client, key):
    old = str(int(time.time()) - 3600)
    response = post(client, key, [bill()], timestamp=old)
    assert response.status_code == 401
    assert "too old" in response.json()["detail"]


def test_missing_or_unknown_key_is_401(client, key):
    assert client.post(URL, content=b"{}").status_code == 401
    fake = {**key, "key_id": "whk_unknown"}
    assert post(client, fake, [bill()]).status_code == 401


def test_revoked_key_stops_working(client, key):
    headers = login_headers(client, "owner@example.com")
    revoked = client.post(f"/api/v1/store/webhook-keys/{key['id']}/revoke", headers=headers)
    assert revoked.json()["revoked_at"] is not None

    assert post(client, key, [bill()]).status_code == 401


def test_bad_bills_are_rejected_with_reasons(client, db, key):
    response = post(
        client,
        key,
        [
            bill("OK-1"),
            bill("BAD-QTY", qty=0),
            bill("BAD-PRICE", price=-5),
            {**bill("BAD-BRANCH"), "branch_code": "BR99"},
            bill("FUTURE", sold_at="2099-01-01T10:00:00+05:00"),
            bill("REFUND", qty=-1, is_refund=True),
        ],
    )

    body = response.json()
    assert (body["received"], body["accepted"]) == (6, 2)
    reasons = {r["bill_no"]: " ".join(r["reasons"]) for r in body["rejected"]}
    assert "Quantity is zero" in reasons["BAD-QTY"]
    assert "Price is negative" in reasons["BAD-PRICE"]
    assert "BR99" in reasons["BAD-BRANCH"]
    assert "in the future" in reasons["FUTURE"]
    assert db.scalar(select(Bill.is_refund).where(Bill.bill_no == "REFUND")) is True


def test_wrong_shape_is_422(client, key):
    assert post(client, key, [{"bill_no": "X"}]).status_code == 422


def test_suspended_store_is_403(client, db, key, shop):
    shop.status = "suspended"
    db.merge(shop)
    db.commit()
    assert post(client, key, [bill()]).status_code == 403


def test_webhook_off_without_master_secret(client, key, monkeypatch):
    monkeypatch.setattr(settings, "webhook_signing_secret", None)
    assert post(client, key, [bill()]).status_code == 503


def test_key_list_hides_the_secret_and_staff_cannot_manage_keys(client, shop, key, make_user):
    headers = login_headers(client, "owner@example.com")
    listed = client.get("/api/v1/store/webhook-keys", headers=headers).json()
    assert [k["key_id"] for k in listed] == [key["key_id"]]
    assert "secret" not in listed[0]
    assert key["secret"] == key_secret(key["key_id"])

    make_user("staff@example.com", Role.STAFF, shop)
    staff = login_headers(client, "staff@example.com")
    assert client.get("/api/v1/store/webhook-keys", headers=staff).status_code == 403


def test_key_of_store_a_only_writes_to_store_a(client, db, key, shop, make_store, make_branch):
    other = make_store("Other Mart")
    make_branch(other, "BR01")

    post(client, key, [bill()])

    assert db.scalar(select(Bill.store_id)) == shop.id


def test_store_b_cannot_revoke_store_a_key(client, key, make_store, make_user):
    other = make_store("Other Mart")
    make_user("other@example.com", Role.STORE_ADMIN, other)
    headers = login_headers(client, "other@example.com")
    response = client.post(f"/api/v1/store/webhook-keys/{key['id']}/revoke", headers=headers)
    assert response.status_code == 404


def test_simulator_signs_like_the_server():
    spec = importlib.util.spec_from_file_location("pos_simulator", ROOT / "tools/pos_simulator.py")
    simulator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(simulator)
    assert simulator.sign("s3cret", "1700000000", b"{}") == sign("s3cret", "1700000000", b"{}")
