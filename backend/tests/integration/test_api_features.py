"""Feature-level API tests: feeds, exports, incidents, reports, enrichment, WebSocket auth."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

import app.models  # noqa: F401 - register tables
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.indicators import Feed
from app.models.users import User


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.export.REPORTS_DIR", tmp_path)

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
    db.add(
        User(
            email="admin@test.threatlens.io",
            hashed_password=hash_password("Admin123!"),
            is_active=True,
            is_superuser=True,
        )
    )
    db.add(
        Feed(
            name="Demo OTX",
            feed_type="otx",
            url="https://example.test",
            api_key_env="OTX_API_KEY",
            enabled=True,
            interval_minutes=15,
        )
    )
    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def headers(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.threatlens.io", "password": "Admin123!"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_feed_list_poll_and_toggle(client, headers):
    feeds = client.get("/api/v1/feeds", headers=headers)
    assert feeds.status_code == 200
    feed = feeds.json()[0]
    assert feed["name"] == "Demo OTX"

    polled = client.post(f"/api/v1/feeds/{feed['id']}/poll", headers=headers)
    assert polled.status_code == 200, polled.text
    assert polled.json()["received"] == 6

    toggled = client.patch(f"/api/v1/feeds/{feed['id']}/toggle", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["enabled"] is False

    assert client.get(f"/api/v1/feeds/{uuid.uuid4()}", headers=headers).status_code == 404


def test_enrichment_endpoints(client, headers):
    reputation = client.get("/api/v1/reputation/ip/8.8.8.8", headers=headers)
    assert reputation.status_code == 200
    assert reputation.json()["type"] == "ip"
    assert "abuseipdb" in reputation.json()["providers"]
    assert client.get("/api/v1/reputation/ip/nope", headers=headers).status_code == 422

    digest = "a" * 64
    hash_lookup = client.get(f"/api/v1/hash/{digest}", headers=headers)
    assert hash_lookup.status_code == 200
    assert "virustotal" in hash_lookup.json()["providers"]
    assert client.get("/api/v1/hash/xyz", headers=headers).status_code == 422

    domain = client.get("/api/v1/domains/example.com", headers=headers)
    assert domain.status_code == 200
    assert "related_indicators" in domain.json()
    assert client.get("/api/v1/domains/!!!", headers=headers).status_code == 422

    listing = client.get("/api/v1/domains?q=example", headers=headers)
    assert listing.status_code == 200


def test_incident_lifecycle_and_report(client, headers):
    created = client.post(
        "/api/v1/incidents",
        json={"title": "Suspicious beaconing", "severity": "critical"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    incident_id = created.json()["id"]
    assert created.json()["timeline"][0]["entry_type"] == "created"

    fetched = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
    assert fetched.status_code == 200

    updated = client.patch(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "investigating"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "investigating"

    note = client.post(
        f"/api/v1/incidents/{incident_id}/timeline",
        json={"content": "Analysed the beacon", "entry_type": "note"},
        headers=headers,
    )
    assert note.status_code == 201

    report = client.post(f"/api/v1/incidents/{incident_id}/report", headers=headers)
    assert report.status_code == 200, report.text
    assert report.json()["status"] == "ready"

    closed = client.patch(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "closed"},
        headers=headers,
    )
    assert closed.json()["closed_at"] is not None

    events = client.get("/api/v1/security-events", headers=headers)
    assert events.status_code == 200
    assert client.get(f"/api/v1/incidents/{uuid.uuid4()}", headers=headers).status_code == 404


def test_report_generation_and_download(client, headers):
    created = client.post(
        "/api/v1/reports",
        json={"name": "Unit report", "parameters": {"min_score": 0}},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    report_id = created.json()["id"]

    download = client.get(f"/api/v1/reports/{report_id}/download", headers=headers)
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")

    listing = client.get("/api/v1/reports", headers=headers)
    assert listing.json()["total"] == 1
    assert client.get(f"/api/v1/reports/{uuid.uuid4()}", headers=headers).status_code == 404


def test_exports(client, headers):
    client.post("/api/v1/indicators", json={"value": "9.9.9.9"}, headers=headers)

    stix = client.get("/api/v1/export/stix", headers=headers)
    assert stix.status_code == 200
    assert stix.json()["type"] == "bundle"

    csv = client.get("/api/v1/export/csv", headers=headers)
    assert csv.status_code == 200
    assert csv.text.startswith("id,value,type")


def test_alert_rule_creation(client, headers):
    created = client.post(
        "/api/v1/alerts/rules",
        json={"name": "High score", "condition": {"min_score": 80}},
        headers=headers,
    )
    assert created.status_code == 201
    rules = client.get("/api/v1/alerts/rules", headers=headers)
    assert rules.json()[0]["name"] == "High score"


def test_websocket_requires_valid_token(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/alerts") as socket:
            socket.receive_json()

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/alerts?token=garbage") as socket:
            socket.receive_json()
