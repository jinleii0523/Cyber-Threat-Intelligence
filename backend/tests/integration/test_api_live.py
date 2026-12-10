import os

import httpx
import pytest

API_URL = os.getenv("THREATLENS_API_URL")

pytestmark = pytest.mark.skipif(
    not API_URL, reason="Set THREATLENS_API_URL to run integration tests against a live stack"
)


def test_health_endpoint():
    response = httpx.get(f"{API_URL}/api/v1/health", timeout=10)
    assert response.status_code == 200
    body = response.json()
    assert body["db"] == "ok"
    assert body["status"] in ("ok", "degraded")


def test_login_and_indicators():
    login = httpx.post(
        f"{API_URL}/api/v1/auth/login",
        json={"email": "admin@threatlens.io", "password": "Admin123!"},
        timeout=10,
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    listing = httpx.get(f"{API_URL}/api/v1/indicators", headers=headers, timeout=10)
    assert listing.status_code == 200
    assert "items" in listing.json()

    me = httpx.get(f"{API_URL}/api/v1/auth/me", headers=headers, timeout=10)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@threatlens.io"
