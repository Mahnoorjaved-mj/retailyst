"""Store Admin routes and multi-tenant isolation for branches and users."""

import pytest
from sqlalchemy import select

from core.backend.models import AuditLog, Role
from tests.helpers import login_headers


@pytest.fixture
def two_stores(make_store, make_branch, make_user):
    """Store A and store B, each with one admin, one staff user and one branch."""
    a, b = make_store("A Mart"), make_store("B Mart")
    data = {"a": a, "b": b}
    for key, store in (("a", a), ("b", b)):
        data[f"{key}_branch"] = make_branch(store, "BR01", f"{store.name} main")
        data[f"{key}_admin"] = make_user(f"admin-{key}@example.com", Role.STORE_ADMIN, store)
        data[f"{key}_staff"] = make_user(f"staff-{key}@example.com", Role.STAFF, store)
    return data


def test_store_settings(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")

    assert client.get("/api/v1/store", headers=headers).json()["name"] == "A Mart"
    updated = client.patch(
        "/api/v1/store",
        json={"date_format": "MM/DD/YYYY", "tax_mode": "exclusive", "week_start": "saturday"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["date_format"] == "MM/DD/YYYY"


def test_staff_cannot_change_store(client, two_stores):
    headers = login_headers(client, "staff-a@example.com")
    assert (
        client.patch("/api/v1/store", json={"name": "Hacked"}, headers=headers).status_code == 403
    )
    assert client.get("/api/v1/store/users", headers=headers).status_code == 403


def test_super_admin_has_no_store_pages(client, make_user):
    make_user(email="root@example.com", role=Role.SUPER_ADMIN)
    headers = login_headers(client, "root@example.com")
    assert client.get("/api/v1/store", headers=headers).status_code == 403


def test_branch_create_update_and_duplicate_code(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")

    created = client.post(
        "/api/v1/store/branches", json={"code": " br02 ", "name": "Gulshan"}, headers=headers
    )
    assert created.status_code == 201
    assert created.json()["code"] == "BR02"

    duplicate = client.post(
        "/api/v1/store/branches", json={"code": "BR01", "name": "Again"}, headers=headers
    )
    assert duplicate.status_code == 409

    branch_id = created.json()["id"]
    renamed = client.patch(
        f"/api/v1/store/branches/{branch_id}", json={"name": "Gulshan-e-Iqbal"}, headers=headers
    )
    assert renamed.json()["name"] == "Gulshan-e-Iqbal"
    codes = [b["code"] for b in client.get("/api/v1/store/branches", headers=headers).json()]
    assert codes == ["BR01", "BR02"]


def test_same_branch_code_is_allowed_in_another_store(client, two_stores):
    # Both stores already have BR01 (from the fixture): codes are unique per store only.
    headers = login_headers(client, "admin-b@example.com")
    codes = [b["code"] for b in client.get("/api/v1/store/branches", headers=headers).json()]
    assert codes == ["BR01"]


def test_user_access_update(client, db, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    staff = two_stores["a_staff"]
    body = {
        "apps": ["stock", "pricing"],
        "branch_ids": [str(two_stores["a_branch"].id)],
        "can_upload": True,
        "can_use_whatsapp": False,
        "can_approve": True,
    }

    response = client.put(f"/api/v1/store/users/{staff.id}/access", json=body, headers=headers)

    assert response.status_code == 200
    assert response.json()["apps"] == ["pricing", "stock"]
    assert response.json()["can_upload"] is True
    me = client.get("/api/v1/auth/me", headers=login_headers(client, "staff-a@example.com")).json()
    assert me["apps"] == ["stock", "pricing"]
    staff_branches = client.get(
        "/api/v1/store/branches", headers=login_headers(client, "staff-a@example.com")
    ).json()
    assert [b["code"] for b in staff_branches] == ["BR01"]
    assert "user.access_changed" in set(db.scalars(select(AuditLog.action)))


def test_unknown_app_in_access_is_rejected(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    staff = two_stores["a_staff"]
    response = client.put(
        f"/api/v1/store/users/{staff.id}/access", json={"apps": ["payroll"]}, headers=headers
    )
    assert response.status_code == 422


def test_admin_cannot_remove_own_admin_rights(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    me = two_stores["a_admin"]
    response = client.post(f"/api/v1/store/users/{me.id}/deactivate", headers=headers)
    assert response.status_code == 400


def test_deactivated_user_cannot_log_in(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    staff = two_stores["a_staff"]

    response = client.post(f"/api/v1/store/users/{staff.id}/deactivate", headers=headers)

    assert response.json()["status"] == "inactive"
    login = client.post(
        "/api/v1/auth/login", json={"email": "staff-a@example.com", "password": "Correct-Horse-9"}
    )
    assert login.status_code == 401


# ---------- Multi-tenant isolation ----------


def test_store_a_cannot_read_or_change_store_b_branches(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    b_branch = two_stores["b_branch"]

    listed = client.get("/api/v1/store/branches", headers=headers).json()
    assert str(b_branch.id) not in [b["id"] for b in listed]
    patched = client.patch(
        f"/api/v1/store/branches/{b_branch.id}", json={"name": "Stolen"}, headers=headers
    )
    assert patched.status_code == 404


def test_store_a_cannot_read_or_change_store_b_users(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    b_staff = two_stores["b_staff"]

    emails = [u["email"] for u in client.get("/api/v1/store/users", headers=headers).json()]
    assert "staff-b@example.com" not in emails
    assert (
        client.get(f"/api/v1/store/users/{b_staff.id}/access", headers=headers).status_code == 404
    )
    assert (
        client.patch(
            f"/api/v1/store/users/{b_staff.id}", json={"full_name": "x"}, headers=headers
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/store/users/{b_staff.id}/deactivate", headers=headers).status_code
        == 404
    )


def test_store_a_cannot_give_access_to_store_b_branch(client, two_stores):
    headers = login_headers(client, "admin-a@example.com")
    response = client.put(
        f"/api/v1/store/users/{two_stores['a_staff'].id}/access",
        json={"branch_ids": [str(two_stores["b_branch"].id)]},
        headers=headers,
    )
    assert response.status_code == 422
