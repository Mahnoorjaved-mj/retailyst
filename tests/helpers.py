"""Small helpers shared by tests."""

from fastapi.testclient import TestClient

PASSWORD = "Correct-Horse-9"


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login_headers(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    return auth_header(login(client, email, password)["access_token"])
