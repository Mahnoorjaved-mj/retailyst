from sqlalchemy import select

from core.backend.models import AuditLog, Role
from tests.helpers import PASSWORD, auth_header, login


def test_login_success_returns_tokens_and_writes_audit_log(client, db, store, make_user):
    user = make_user(email="ali@example.com", store=store)

    body = login(client, "  ALI@example.com ")

    assert body["access_token"] and body["refresh_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "ali@example.com"
    log = db.scalars(select(AuditLog).where(AuditLog.action == "auth.login")).one()
    assert log.user_id == user.id
    assert log.store_id == store.id


def test_login_wrong_password_returns_generic_401(client, db, make_user):
    make_user(email="admin@example.com", role=Role.SUPER_ADMIN)

    wrong_password = client.post(
        "/api/v1/auth/login", json={"email": "admin@example.com", "password": "wrong"}
    )
    unknown_email = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == unknown_email.json()["detail"]
    assert db.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed")).all()


def test_login_inactive_user_is_rejected(client, store, make_user):
    make_user(email="old@example.com", store=store, is_active=False)

    response = client.post(
        "/api/v1/auth/login", json={"email": "old@example.com", "password": PASSWORD}
    )

    assert response.status_code == 401


def test_me_with_token(client, store, make_user):
    make_user(email="sara@example.com", role=Role.STORE_ADMIN, store=store)
    tokens = login(client, "sara@example.com")

    response = client.get("/api/v1/auth/me", headers=auth_header(tokens["access_token"]))

    assert response.status_code == 200
    assert response.json()["role"] == "store_admin"
    assert response.json()["store_id"] == str(store.id)


def test_me_without_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_with_bad_token(client):
    response = client.get("/api/v1/auth/me", headers=auth_header("not-a-token"))
    assert response.status_code == 401


def test_refresh_returns_new_tokens(client, store, make_user):
    make_user(email="sara@example.com", store=store)
    tokens = login(client, "sara@example.com")

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 200
    new_access = response.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=auth_header(new_access)).status_code == 200


def test_access_token_cannot_be_used_as_refresh_token(client, store, make_user):
    make_user(email="sara@example.com", store=store)
    tokens = login(client, "sara@example.com")

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]})

    assert response.status_code == 401
