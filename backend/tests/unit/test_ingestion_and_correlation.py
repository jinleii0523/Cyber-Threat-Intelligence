from datetime import UTC, datetime

from sqlalchemy import func, select

from app.models.alerts import Alert
from app.models.incidents import SecurityEvent
from app.models.indicators import Enrichment, Feed, Indicator
from app.services import ingestion
from app.services.correlation import alert_payload, correlate
from app.services.ingestion import fetch_feed_records, ingest_records, synthetic_records


class FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


def make_feed(db, feed_type: str = "otx", name: str = "Test Feed") -> Feed:
    feed = Feed(
        name=name,
        feed_type=feed_type,
        url="https://example.test",
        api_key_env="OTX_API_KEY",
        enabled=True,
        interval_minutes=15,
    )
    db.add(feed)
    db.commit()
    db.refresh(feed)
    return feed


def test_ingest_creates_scores_and_merges(db, monkeypatch):
    monkeypatch.setattr(ingestion, "index_indicator", lambda indicator: True)
    monkeypatch.setattr(ingestion, "publish_alert", lambda payload: True)
    feed = make_feed(db)
    records = [
        {"value": "185.220.101.34", "type": "ip", "source_name": "Feed A", "description": "tor"},
        {"value": "evil.example.com", "type": "domain", "source_name": "Feed A"},
        {"value": "not an indicator", "source_name": "Feed A"},
    ]

    stats = ingest_records(db, feed, records)
    assert stats["created"] == 2
    assert stats["errors"] == 1
    assert feed.last_status == "success"

    indicator = db.scalar(select(Indicator).where(Indicator.value == "185.220.101.34"))
    assert 0 <= indicator.severity_score <= 100
    assert indicator.country is not None  # synthetic enrichment supplies a country
    assert indicator.sources[0].source_name == "Feed A"
    assert db.scalar(select(func.count()).select_from(Enrichment)) > 0

    stats_again = ingest_records(db, feed, records[:1])
    assert stats_again["merged"] == 1
    assert (
        db.scalar(
            select(func.count()).select_from(Indicator).where(Indicator.value == "185.220.101.34")
        )
        == 1
    )


def test_fetch_feed_records_falls_back_to_synthetic(db):
    feed = make_feed(db, feed_type="otx")
    records = fetch_feed_records(feed)
    assert len(records) == 6
    assert all(record["raw"]["synthetic"] for record in records)


def test_synthetic_records_are_deterministic_per_hour(db):
    feed = make_feed(db)
    assert [r["value"] for r in synthetic_records(feed, count=3)] == [
        r["value"] for r in synthetic_records(feed, count=3)
    ]


def test_fetch_feed_records_handles_adapter_errors(db, monkeypatch):
    feed = make_feed(db, feed_type="urlhaus")

    def boom(feed):
        raise RuntimeError("network down")

    monkeypatch.setitem(ingestion.ADAPTERS, "urlhaus", boom)
    records = fetch_feed_records(feed)
    assert records and all(record["raw"]["synthetic"] for record in records)


def test_otx_adapter(monkeypatch):
    feed = Feed(name="OTX", feed_type="otx", api_key_env="OTX_API_KEY")
    monkeypatch.setattr(ingestion, "_key", lambda f: "key")
    monkeypatch.setattr(
        ingestion.httpx,
        "get",
        lambda *a, **k: FakeResponse(
            {
                "results": [
                    {
                        "id": "p1",
                        "name": "Pulse",
                        "indicators": [{"indicator": "1.2.3.4", "type": "IPv4"}],
                    }
                ]
            }
        ),
    )
    records = ingestion._fetch_otx(feed)
    assert records[0]["value"] == "1.2.3.4"
    assert records[0]["source_name"] == "AlienVault OTX"


def test_abuseipdb_adapter(monkeypatch):
    feed = Feed(name="AbuseIPDB", feed_type="abuseipdb", api_key_env="ABUSEIPDB_API_KEY")
    monkeypatch.setattr(ingestion, "_key", lambda f: "key")
    monkeypatch.setattr(
        ingestion.httpx,
        "get",
        lambda *a, **k: FakeResponse(
            {"data": [{"ipAddress": "9.9.9.9", "abuseConfidenceScore": 95}]}
        ),
    )
    records = ingestion._fetch_abuseipdb(feed)
    assert records[0]["value"] == "9.9.9.9"
    assert records[0]["type"] == "ip"


def test_urlhaus_adapter_uses_auth_header(monkeypatch):
    feed = Feed(name="URLhaus", feed_type="urlhaus", api_key_env="ABUSECH_AUTH_KEY")
    captured = {}

    def fake_post(url, headers=None, **kwargs):
        captured["headers"] = headers
        return FakeResponse(
            {"urls": [{"url": "http://bad.example/x", "threat": "malware_download"}]}
        )

    monkeypatch.setattr(ingestion, "_key", lambda f: "secret")
    monkeypatch.setattr(ingestion.httpx, "post", fake_post)
    records = ingestion._fetch_urlhaus(feed)
    assert captured["headers"] == {"Auth-Key": "secret"}
    assert records[0]["value"] == "http://bad.example/x"


def test_malwarebazaar_adapter(monkeypatch):
    feed = Feed(name="MB", feed_type="malwarebazaar", api_key_env="ABUSECH_AUTH_KEY")
    monkeypatch.setattr(ingestion, "_key", lambda f: "")
    monkeypatch.setattr(
        ingestion.httpx,
        "post",
        lambda *a, **k: FakeResponse(
            {"data": [{"sha256_hash": "a" * 64, "file_type": "exe", "signature": "AgentTesla"}]}
        ),
    )
    records = ingestion._fetch_malwarebazaar(feed)
    assert records[0]["value"] == "a" * 64
    assert records[0]["type"] == "hash"


def test_threatfox_adapter_strips_port(monkeypatch):
    feed = Feed(name="TF", feed_type="threatfox", api_key_env="ABUSECH_AUTH_KEY")
    monkeypatch.setattr(ingestion, "_key", lambda f: "")
    monkeypatch.setattr(
        ingestion.httpx,
        "post",
        lambda *a, **k: FakeResponse(
            {
                "data": [
                    {
                        "ioc": "10.1.2.3:443",
                        "ioc_type": "ip:port",
                        "malware_printable": "CobaltStrike",
                    }
                ]
            }
        ),
    )
    records = ingestion._fetch_threatfox(feed)
    assert records[0]["value"] == "10.1.2.3"


def test_feodo_adapter(monkeypatch):
    feed = Feed(name="Feodo", feed_type="feodo", api_key_env="ABUSECH_AUTH_KEY")
    monkeypatch.setattr(ingestion, "_key", lambda f: "")
    monkeypatch.setattr(
        ingestion.httpx,
        "get",
        lambda *a, **k: FakeResponse([{"ip_address": "5.6.7.8", "malware": "Emotet"}]),
    )
    records = ingestion._fetch_feodo(feed)
    assert records[0]["value"] == "5.6.7.8"


def test_cisa_kev_adapter(monkeypatch):
    feed = Feed(name="KEV", feed_type="cisa_kev")
    monkeypatch.setattr(
        ingestion.httpx,
        "get",
        lambda *a, **k: FakeResponse(
            {
                "vulnerabilities": [
                    {
                        "cveID": "CVE-2024-3400",
                        "vulnerabilityName": "PAN-OS RCE",
                        "vendorProject": "Palo Alto",
                    }
                ]
            }
        ),
    )
    records = ingestion._fetch_cisa_kev(feed)
    assert records[0]["value"] == "CVE-2024-3400"


def test_correlate_creates_alerts_for_internal_sightings(db):
    indicator = Indicator(
        value="10.0.0.5",
        type="ip",
        severity_score=55,
        last_seen=datetime.now(UTC),
    )
    db.add(indicator)
    db.flush()
    db.add(SecurityEvent(event_type="firewall.deny", source_ip="10.0.0.5"))
    db.flush()

    created = correlate(db, indicator)
    assert len(created) == 1
    assert created[0].title.startswith("Internal sightings")

    # Second pass must not duplicate an open alert.
    assert correlate(db, indicator) == []
    assert db.scalar(select(func.count()).select_from(Alert)) == 1


def test_correlate_threshold_alert_and_payload(db):
    indicator = Indicator(value="evil.example", type="domain", severity_score=91)
    db.add(indicator)
    db.flush()

    created = correlate(db, indicator)
    assert len(created) == 1
    payload = alert_payload(created[0], indicator)
    assert payload["event"] == "alert.created"
    assert payload["severity"] == "critical"
    assert payload["value"] == "evil.example"


def test_correlate_below_threshold_creates_nothing(db):
    indicator = Indicator(value="quiet.example", type="domain", severity_score=10)
    db.add(indicator)
    db.flush()
    assert correlate(db, indicator) == []
