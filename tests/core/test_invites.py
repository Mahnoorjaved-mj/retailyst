"""Invite and password reset flows."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from core.backend import email as email_module
from core.backend.models import Invite, Role, User
from tests.helpers import PASSWORD, login, login_headers


def _token_from_last_email() -> str:
    body = email_module.console_outbox[-1].body
    return re.search(r"token=([\w-]+)", body).group(1)


def _invite_staff(client, store, make_user, email="new@example.com"):
    make_user(email="admin@example.com", role=Role.STORE_ADMIN, store=store)
    headers = login_headers(client, "admin@example.com")
    response = client.post(
        "/api/v1/store/users",
        json={"email": email, "full_name": "New Person", "role": "staff"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_invite_then_accept_sets_password_and_logs_in(client, store, make_user):
    created = _invite_staff(client, store, make_user)
    assert created["status"] == "invited"
    assert "accept-invite?token=" in email_module.console_outbox[-1].body

    # Cannot log in before accepting.
    no_password = client.post(
        "/api/v1/auth/login", json={"email": "new@example.com", "password": "anything"}
    )
    assert no_password.status_code == 401

    response = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": _token_from_last_email(), "password": "My-New-Pass-1"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "new@example.com"
    assert login(client, "new@example.com", "My-New-Pass-1")["access_token"]


def test_invite_link_works_only_once(client, store, make_user):
    _invite_staff(client, store, make_user)
    token = _token_from_last_email()
    body = {"token": token, "password": "My-New-Pass-1"}

    assert client.post("/api/v1/auth/accept-invite", json=body).status_code == 200
    assert client.post("/api/v1/auth/accept-invite", json=body).status_code == 400


def test_expired_invite_is_rejected(client, db, store, make_user):
    _invite_staff(client, store, make_user)
    token = _token_from_last_email()
    invite = db.scalars(select(Invite)).one()
    invite.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()

    response = client.post(
        "/api/v1/auth/accept-invite", json={"token": token, "password": "My-New-Pass-1"}
    )

    assert response.status_code == 400


def test_short_password_is_rejected(client, store, make_user):
    _invite_staff(client, store, make_user)
    response = client.post(
        "/api/v1/auth/accept-invite", json={"token": _token_from_last_email(), "password": "short"}
    )
    assert response.status_code == 422


def test_forgot_and_reset_password(client, db, store, make_user):
    make_user(email="sara@example.com", store=store)

    response = client.post("/api/v1/auth/forgot-password", json={"email": "sara@example.com"})
    assert response.status_code == 202
    token = _token_from_last_email()

    reset = client.post(
        "/api/v1/auth/reset-password", json={"token": token, "password": "Brand-New-Pass-2"}
    )
    assert reset.status_code == 200

    assert login(client, "sara@example.com", "Brand-New-Pass-2")
    old = client.post(
        "/api/v1/auth/login", json={"email": "sara@example.com", "password": PASSWORD}
    )
    assert old.status_code == 401
    # The reset link cannot be used twice.
    again = client.post(
        "/api/v1/auth/reset-password", json={"token": token, "password": "Another-Pass-3"}
    )
    assert again.status_code == 400


def test_forgot_password_gives_same_answer_for_unknown_email(client, store, make_user):
    make_user(email="sara@example.com", store=store)

    known = client.post("/api/v1/auth/forgot-password", json={"email": "sara@example.com"})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(email_module.console_outbox) == 1


def test_reset_token_cannot_accept_invite(client, db, store, make_user):
    make_user(email="sara@example.com", store=store)
    client.post("/api/v1/auth/forgot-password", json={"email": "sara@example.com"})

    response = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": _token_from_last_email(), "password": "My-New-Pass-1"},
    )

    assert response.status_code == 400
    assert db.scalar(select(User).where(User.email == "sara@example.com")).password_hash
