"""Access control: each step of the fixed order returns 403 when it should."""

from typing import Annotated

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient

from core.backend.access import AccessDenied, check_access, openable_apps
from core.backend.deps import require_access
from core.backend.main import app as main_app
from core.backend.models import (
    Role,
    StoreApp,
    StoreFeature,
    User,
    UserAppAccess,
    UserBranchAccess,
)
from tests.helpers import login_headers

# A tiny app with one route that uses every check, including the branch check.
_router = APIRouter()


@_router.get("/stock/branches/{branch_id}/forecast")
def _forecast(
    branch_id: str,
    user: Annotated[User, Depends(require_access("stock", "stock.forecast", "branch_id"))],
) -> dict:
    return {"ok": True}


_test_app = FastAPI()
_test_app.include_router(_router)
_test_app.dependency_overrides = main_app.dependency_overrides


@pytest.fixture
def setup(db, store, make_branch, make_user):
    """Staff user with the Stock app and branch BR01 only."""
    br01 = make_branch(store, "BR01")
    br02 = make_branch(store, "BR02")
    staff = make_user(email="staff@example.com", store=store)
    db.add_all(
        [
            UserAppAccess(user_id=staff.id, app_key="stock"),
            UserBranchAccess(user_id=staff.id, branch_id=br01.id),
        ]
    )
    db.commit()
    return {"store": store, "br01": br01, "br02": br02, "staff": staff}


def _get(client, branch, headers):
    return TestClient(_test_app).get(f"/stock/branches/{branch.id}/forecast", headers=headers)


def test_all_checks_pass(client, setup):
    headers = login_headers(client, "staff@example.com")
    assert _get(client, setup["br01"], headers).status_code == 200


def test_store_suspended_is_403(client, db, setup):
    headers = login_headers(client, "staff@example.com")
    setup["store"].status = "suspended"
    db.merge(setup["store"])
    db.commit()

    response = _get(client, setup["br01"], headers)

    assert response.status_code == 403
    assert "suspended" in response.json()["detail"]


def test_app_off_for_store_is_403(client, db, setup):
    headers = login_headers(client, "staff@example.com")
    db.add(StoreApp(store_id=setup["store"].id, app_key="stock", enabled=False))
    db.commit()

    response = _get(client, setup["br01"], headers)

    assert response.status_code == 403
    assert "turned off for your store" in response.json()["detail"]


def test_feature_off_for_store_is_403(client, db, setup):
    headers = login_headers(client, "staff@example.com")
    db.add(StoreFeature(store_id=setup["store"].id, feature_key="stock.forecast", enabled=False))
    db.commit()

    response = _get(client, setup["br01"], headers)

    assert response.status_code == 403
    assert "Demand forecast" in response.json()["detail"]


def test_user_without_app_is_403(client, db, setup):
    headers = login_headers(client, "staff@example.com")
    db.query(UserAppAccess).delete()
    db.commit()

    response = _get(client, setup["br01"], headers)

    assert response.status_code == 403
    assert "do not have access to the Stock app" in response.json()["detail"]


def test_user_without_branch_is_403(client, setup):
    headers = login_headers(client, "staff@example.com")

    response = _get(client, setup["br02"], headers)

    assert response.status_code == 403
    assert "branch" in response.json()["detail"]


def test_checks_run_in_the_fixed_order(db, setup):
    """With everything wrong at once, the first check in the order is the one reported."""
    store, staff = setup["store"], setup["staff"]
    db.add(StoreApp(store_id=store.id, app_key="stock", enabled=False))
    db.query(UserAppAccess).delete()
    store.status = "suspended"
    db.merge(store)
    db.commit()

    with pytest.raises(AccessDenied, match="suspended"):
        check_access(db, staff, "stock", "stock.forecast", setup["br02"].id)

    store.status = "active"
    db.merge(store)
    db.commit()
    with pytest.raises(AccessDenied, match="turned off for your store"):
        check_access(db, staff, "stock", "stock.forecast", setup["br02"].id)


def test_store_admin_has_every_app_and_branch(db, setup, make_user):
    admin = make_user(email="boss@example.com", role=Role.STORE_ADMIN, store=setup["store"])
    check_access(db, admin, "pricing", "pricing.suggestions", setup["br02"].id)


def test_store_admin_cannot_use_other_store_branch(db, setup, make_store, make_branch, make_user):
    other_branch = make_branch(make_store("Other Mart"), "BR01")
    admin = make_user(email="boss@example.com", role=Role.STORE_ADMIN, store=setup["store"])

    with pytest.raises(AccessDenied, match="branch"):
        check_access(db, admin, "stock", branch_id=other_branch.id)


def test_super_admin_skips_store_checks(db, make_user):
    admin = make_user(email="root@example.com", role=Role.SUPER_ADMIN)
    check_access(db, admin, "stock", "stock.forecast")


def test_me_lists_only_openable_apps(client, db, setup):
    db.add(StoreApp(store_id=setup["store"].id, app_key="pricing", enabled=False))
    db.add(UserAppAccess(user_id=setup["staff"].id, app_key="pricing"))
    db.commit()

    me = client.get("/api/v1/auth/me", headers=login_headers(client, "staff@example.com")).json()

    assert me["apps"] == ["stock"]
    assert me["permissions"]["can_upload"] is False
    assert openable_apps(db, setup["staff"]) == ["stock"]


def test_app_ping_follows_access(client, setup):
    headers = login_headers(client, "staff@example.com")
    assert client.get("/api/v1/stock/ping", headers=headers).status_code == 200
    assert client.get("/api/v1/pricing/ping", headers=headers).status_code == 403
