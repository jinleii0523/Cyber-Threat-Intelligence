"""End-to-end API tests against in-memory SQLite (no containers required)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - register tables
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.users import Permission, Role, User


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    db = testing_session()
    role = Role(
        name="SOC Analyst",
        permissions=[
            Permission(name="indicators:read"),
            Permission(name="indicators:write"),
        ],
    )
    user = User(
        email="analyst@threatlens.io",
        hashed_password=hash_password("Secret123!"),
        is_active=True,
        roles=[role],
    )
    db.add(user)
    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _token(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@threatlens.io", "password": "Secret123!"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_health_is_public_and_checks_db(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["db"] == "ok"


def test_login_and_me(client):
    token = _token(client)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "analyst@threatlens.io"
    assert me.json()["roles"][0]["name"] == "SOC Analyst"


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@threatlens.io", "password": "wrong"},
    )
    assert response.status_code == 401


def test_anonymous_access_is_rejected(client):
    assert client.get("/api/v1/indicators").status_code == 401


def test_indicator_create_list_and_update(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    created = client.post(
        "/api/v1/indicators",
        json={"value": "185.220.101.34", "tags": ["tor"]},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["type"] == "ip"
    assert body["tags"][0]["name"] == "tor"

    listing = client.get("/api/v1/indicators", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    patched = client.patch(
        f"/api/v1/indicators/{body['id']}",
        json={"description": "tor exit node"},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["description"] == "tor exit node"


def test_duplicate_indicator_is_merged(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    first = client.post("/api/v1/indicators", json={"value": "evil.example.com"}, headers=headers)
    second = client.post("/api/v1/indicators", json={"value": "evil.example.com"}, headers=headers)
    assert first.status_code == 201
    assert second.json()["id"] == first.json()["id"]


def test_search_falls_back_to_sql(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    client.post("/api/v1/indicators", json={"value": "1.2.3.4"}, headers=headers)
    response = client.get("/api/v1/search?q=1.2.3", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] >= 1


def test_rbac_denies_missing_permission(client):
    # The test user has indicator permissions but nothing for alerts:write.
    headers = {"Authorization": f"Bearer {_token(client)}"}
    response = client.post(
        "/api/v1/alerts/rules",
        json={"name": "nope"},
        headers=headers,
    )
    assert response.status_code == 403
