import pytest

from core.backend.models import Role
from tests.helpers import auth_header, login

APPS = ["assortment", "stock", "pricing", "assistant"]


@pytest.mark.parametrize("app_key", APPS)
def test_app_ping_requires_login(client, app_key):
    assert client.get(f"/api/v1/{app_key}/ping").status_code == 401


@pytest.mark.parametrize("app_key", APPS)
def test_app_ping_with_login(client, store, make_user, app_key):
    make_user(email="admin@example.com", role=Role.STORE_ADMIN, store=store)
    tokens = login(client, "admin@example.com")

    response = client.get(f"/api/v1/{app_key}/ping", headers=auth_header(tokens["access_token"]))

    assert response.status_code == 200
    assert response.json() == {"app": app_key, "status": "ok"}
