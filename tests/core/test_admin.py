"""Super Admin routes: stores, switches, first Store Admin, audit log."""

from sqlalchemy import select

from core.backend import email as email_module
from core.backend.models import AuditLog, Role
from tests.helpers import PASSWORD, login_headers

NEW_STORE = {
    "name": "Karachi Fresh Mart",
    "country": "pk",
    "currency": "pkr",
    "timezone": "Asia/Karachi",
    "date_format": "DD/MM/YYYY",
    "tax_mode": "inclusive",
    "week_start": "monday",
}


def _root(client, make_user):
    make_user(email="root@example.com", role=Role.SUPER_ADMIN)
    return login_headers(client, "root@example.com")


def _actions(db) -> list[str]:
    return list(db.scalars(select(AuditLog.action)))


def test_create_list_and_get_store(client, db, make_user):
    headers = _root(client, make_user)

    created = client.post("/api/v1/admin/stores", json=NEW_STORE, headers=headers)
    assert created.status_code == 201
    store = created.json()
    assert store["country"] == "PK" and store["currency"] == "PKR"
    assert store["status"] == "active" and store["branch_count"] == 0

    listed = client.get("/api/v1/admin/stores?search=fresh", headers=headers).json()
    assert [s["name"] for s in listed] == ["Karachi Fresh Mart"]
    assert client.get(f"/api/v1/admin/stores/{store['id']}", headers=headers).status_code == 200
    assert "store.created" in _actions(db)


def test_bad_store_settings_are_rejected(client, make_user):
    headers = _root(client, make_user)
    bad = {**NEW_STORE, "timezone": "Mars/Base", "date_format": "YY/DD/MM"}
    assert client.post("/api/v1/admin/stores", json=bad, headers=headers).status_code == 422


def test_suspend_blocks_store_users_and_reactivate_restores(client, db, store, make_user):
    headers = _root(client, make_user)
    make_user(email="boss@example.com", role=Role.STORE_ADMIN, store=store)
    boss = login_headers(client, "boss@example.com")

    client.post(f"/api/v1/admin/stores/{store.id}/suspend", headers=headers)

    assert client.get("/api/v1/store", headers=boss).status_code == 403
    login_again = client.post(
        "/api/v1/auth/login", json={"email": "boss@example.com", "password": PASSWORD}
    )
    assert login_again.status_code == 403
    assert "suspended" in login_again.json()["detail"]
    listed = client.get("/api/v1/admin/stores?status=suspended", headers=headers).json()
    assert len(listed) == 1

    client.post(f"/api/v1/admin/stores/{store.id}/reactivate", headers=headers)

    assert client.get("/api/v1/store", headers=boss).status_code == 200
    assert {"store.suspended", "store.reactivated"} <= set(_actions(db))


def test_app_and_feature_switches(client, db, store, make_user):
    headers = _root(client, make_user)
    base = f"/api/v1/admin/stores/{store.id}"

    apps = client.get(f"{base}/apps", headers=headers).json()
    stock = next(a for a in apps if a["key"] == "stock")
    assert stock["enabled"] is True
    assert any(f["key"] == "stock.forecast" for f in stock["features"])

    after_app = client.put(f"{base}/apps/stock", json={"enabled": False}, headers=headers).json()
    assert next(a for a in after_app if a["key"] == "stock")["enabled"] is False

    after_feature = client.put(
        f"{base}/features/assistant.whatsapp", json={"enabled": True}, headers=headers
    ).json()
    assistant = next(a for a in after_feature if a["key"] == "assistant")
    assert next(f for f in assistant["features"] if f["key"] == "assistant.whatsapp")["enabled"]

    unknown = client.put(f"{base}/apps/payroll", json={"enabled": True}, headers=headers)
    assert unknown.status_code == 404
    assert {"store.app_switched", "store.feature_switched"} <= set(_actions(db))


def test_invite_first_store_admin(client, store, make_user):
    headers = _root(client, make_user)

    response = client.post(
        f"/api/v1/admin/stores/{store.id}/store-admin",
        json={"email": "Owner@Example.com", "full_name": "Store Owner"},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["role"] == "store_admin"
    assert response.json()["status"] == "invited"
    assert email_module.console_outbox[-1].to == "owner@example.com"
    duplicate = client.post(
        f"/api/v1/admin/stores/{store.id}/store-admin",
        json={"email": "owner@example.com", "full_name": "Again"},
        headers=headers,
    )
    assert duplicate.status_code == 409


def test_audit_log_filters_by_store(client, make_store, make_user):
    headers = _root(client, make_user)
    store_a, store_b = make_store("A Mart"), make_store("B Mart")
    client.post(f"/api/v1/admin/stores/{store_a.id}/suspend", headers=headers)
    client.post(f"/api/v1/admin/stores/{store_b.id}/suspend", headers=headers)

    rows = client.get(f"/api/v1/admin/audit-log?store_id={store_a.id}", headers=headers).json()

    assert rows and all(r["store_id"] == str(store_a.id) for r in rows)
    assert rows[0]["user_email"] == "root@example.com"
    dated = client.get(
        "/api/v1/admin/audit-log?date_from=2000-01-01&date_to=2000-01-02", headers=headers
    )
    assert dated.json() == []


def test_only_super_admin_can_use_admin_routes(client, store, make_user):
    make_user(email="boss@example.com", role=Role.STORE_ADMIN, store=store)
    headers = login_headers(client, "boss@example.com")

    assert client.get("/api/v1/admin/stores", headers=headers).status_code == 403
    assert client.post("/api/v1/admin/stores", json=NEW_STORE, headers=headers).status_code == 403
