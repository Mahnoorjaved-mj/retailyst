"""Phase 6 security: refresh token rotation, logout, login rate limit, upload clean-up and retry.

Neon is far away, so each test checks several things in one flow.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from core.backend.config import settings
from core.backend.datahub.models import StoredFile, Upload
from core.backend.datahub.service import RESTARTED
from core.backend.invites import create_token as create_link_token
from core.backend.jobs.cleanup import startup_cleanup
from core.backend.models import AuditLog, Role, WebhookEvent
from tests.helpers import PASSWORD, auth_header, login, login_headers

PRODUCTS_CSV = b"SKU,Product Name,Category\nSKU-1,Milk 1L,Dairy\nSKU-2,Bread,Bakery\n"


def _refresh(client, token: str):
    return client.post("/api/v1/auth/refresh", json={"refresh_token": token})


def test_refresh_rotates_and_reuse_revokes_the_family(client, db, store, make_user, monkeypatch):
    make_user(email="sara@example.com", store=store)
    first = login(client, "sara@example.com")["refresh_token"]

    rotated = _refresh(client, first)
    assert rotated.status_code == 200
    second = rotated.json()["refresh_token"]
    assert second != first
    me = client.get("/api/v1/auth/me", headers=auth_header(rotated.json()["access_token"]))
    assert me.status_code == 200

    # Used again at once (two tabs): refused, but the new token keeps working.
    assert _refresh(client, first).status_code == 401
    third = _refresh(client, second).json()["refresh_token"]

    # Used again after the grace time: someone may have stolen it, so the family is revoked.
    monkeypatch.setattr(settings, "refresh_reuse_grace_seconds", 0)
    assert _refresh(client, first).status_code == 401
    assert _refresh(client, third).status_code == 401
    assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.refresh_reuse"))


def test_logout_revokes_and_is_idempotent(client, store, make_user):
    make_user(email="sara@example.com", store=store)
    token = login(client, "sara@example.com")["refresh_token"]
    other_login = login(client, "sara@example.com")["refresh_token"]

    for _ in range(2):
        response = client.post("/api/v1/auth/logout", json={"refresh_token": token})
        assert response.status_code == 204
    assert client.post("/api/v1/auth/logout", json={"refresh_token": "nonsense"}).status_code == 204

    assert _refresh(client, token).status_code == 401
    assert _refresh(client, other_login).status_code == 200  # other devices stay logged in


def test_password_reset_and_deactivation_revoke_all_tokens(client, db, store, make_user):
    sara = make_user(email="sara@example.com", store=store)
    make_user(email="admin@example.com", role=Role.STORE_ADMIN, store=store)
    ali = make_user(email="ali@example.com", store=store)
    sara_token = login(client, "sara@example.com")["refresh_token"]
    ali_token = login(client, "ali@example.com")["refresh_token"]

    link = create_link_token(db, sara, "password_reset")
    db.commit()
    reset = client.post(
        "/api/v1/auth/reset-password", json={"token": link, "password": "New-Password-1"}
    )
    assert reset.status_code == 200
    assert _refresh(client, sara_token).status_code == 401

    admin = login_headers(client, "admin@example.com")
    assert client.post(f"/api/v1/store/users/{ali.id}/deactivate", headers=admin).is_success
    assert _refresh(client, ali_token).status_code == 401


def _try_login(client, email: str, password: str = "wrong-password"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_login_rate_limit_per_email(client, store, make_user, monkeypatch):
    monkeypatch.setattr(settings, "login_max_failed_per_email", 2)
    make_user(email="sara@example.com", store=store)
    make_user(email="ali@example.com", store=store)

    # A successful login starts the count again for that email.
    assert _try_login(client, "sara@example.com").status_code == 401
    assert _try_login(client, "sara@example.com", PASSWORD).status_code == 200
    assert _try_login(client, "sara@example.com").status_code == 401
    assert _try_login(client, "sara@example.com").status_code == 401

    blocked = _try_login(client, "sara@example.com", PASSWORD)  # even the right password
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Too many failed logins. Try again in 15 minutes."
    assert 0 < int(blocked.headers["Retry-After"]) <= 15 * 60

    assert _try_login(client, "ali@example.com", PASSWORD).status_code == 200  # other emails


def test_login_rate_limit_per_ip(client, db, monkeypatch):
    monkeypatch.setattr(settings, "login_max_failed_per_ip", 3)
    for n in range(3):
        assert _try_login(client, f"user{n}@example.com").status_code == 401

    blocked = _try_login(client, "someone-else@example.com")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert db.scalar(select(func.count()).select_from(AuditLog)) == 3  # blocked tries not counted


def test_startup_cleanup_then_retry_loads_the_kept_file(client, db, store, make_user):
    admin = make_user(email="admin@example.com", role=Role.STORE_ADMIN, store=store)
    headers = login_headers(client, "admin@example.com")
    mapping = {"sku": "SKU", "product": "Product Name", "category": "Category"}

    stuck = Upload(
        store_id=store.id, user_id=admin.id, file_name="p.csv", kind="products", status="pending"
    )
    old = Upload(
        store_id=store.id,
        user_id=admin.id,
        file_name="old.csv",
        kind="products",
        status="failed",
        created_at=datetime.now(UTC) - timedelta(days=settings.upload_file_keep_days + 1),
    )
    stuck.mapping = old.mapping = mapping
    event = WebhookEvent(
        store_id=store.id, key_id="whk_test", payload={}, status="processing", rejected=[]
    )
    db.add_all([stuck, old, event])
    db.flush()
    db.add_all(
        [
            StoredFile(upload_id=stuck.id, content=PRODUCTS_CSV),
            StoredFile(upload_id=old.id, content=PRODUCTS_CSV),
        ]
    )
    db.commit()

    counts = startup_cleanup()

    assert counts["stuck_uploads"] == 1
    assert counts["stuck_webhook_events"] == 1
    assert counts["old_upload_files"] == 1
    report = client.get(f"/api/v1/data/uploads/{stuck.id}", headers=headers).json()
    assert report["status"] == "failed"
    assert report["message"] == RESTARTED
    assert report["can_retry"] is True
    db.refresh(event)
    assert event.status == "failed" and "restarted" in event.error

    # The old upload lost its file: no retry. The stuck one is processed from its kept file.
    assert client.post(f"/api/v1/data/uploads/{old.id}/retry", headers=headers).status_code == 409
    retried = client.post(f"/api/v1/data/uploads/{stuck.id}/retry", headers=headers)
    assert retried.status_code == 202
    report = client.get(f"/api/v1/data/uploads/{stuck.id}", headers=headers).json()
    assert report["status"] == "done"
    assert report["rows_ok"] == 2
    assert report["can_retry"] is False
    assert client.post(f"/api/v1/data/uploads/{stuck.id}/retry", headers=headers).status_code == 409
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 0


def test_new_upload_keeps_its_file_only_until_done(client, db, store, make_user):
    make_user(email="admin@example.com", role=Role.STORE_ADMIN, store=store)
    headers = login_headers(client, "admin@example.com")

    response = client.post(
        "/api/v1/data/uploads",
        data={"kind": "products"},
        files={"file": ("p.csv", PRODUCTS_CSV)},
        headers=headers,
    )

    assert response.status_code == 202
    upload = db.get(Upload, response.json()["id"])
    assert upload.status == "done"
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 0
