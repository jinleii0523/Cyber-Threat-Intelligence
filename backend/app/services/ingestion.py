"""Feed adapters and the ingest pipeline (normalise, dedupe, enrich, score)."""

import hashlib
import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.indicators import Enrichment, Feed, Indicator
from app.services import dedupe
from app.services.correlation import alert_payload, correlate
from app.services.enrichment import enrich_indicator, enrichment_ttl
from app.services.normalise import normalise_indicator
from app.services.realtime import publish_alert
from app.services.scoring import score_indicator
from app.services.search import index_indicator

logger = logging.getLogger(__name__)

SOURCE_NAMES = {
    "otx": "AlienVault OTX",
    "abuseipdb": "AbuseIPDB",
    "urlhaus": "URLhaus",
    "malwarebazaar": "MalwareBazaar",
    "threatfox": "ThreatFox",
    "feodo": "Feodo Tracker",
    "cisa_kev": "CISA KEV",
}


def _key(feed: Feed) -> str:
    if not feed.api_key_env:
        return ""
    return getattr(settings, feed.api_key_env, "") or ""


def _source(feed: Feed) -> str:
    return SOURCE_NAMES.get(feed.feed_type, feed.name)


def _fetch_otx(feed: Feed) -> list[dict]:
    key = _key(feed)
    if not key:
        return []
    response = httpx.get(
        "https://otx.alienvault.com/api/v1/pulses/subscribed",
        headers={"X-OTX-API-KEY": key},
        params={"limit": 20},
        timeout=10,
    )
    response.raise_for_status()
    records = []
    for pulse in response.json().get("results", []):
        for item in pulse.get("indicators", []):
            records.append(
                {
                    "value": item.get("indicator"),
                    "type": item.get("type"),
                    "description": pulse.get("name"),
                    "source_name": _source(feed),
                    "raw": {"pulse_id": pulse.get("id")},
                }
            )
    return records


def _fetch_abuseipdb(feed: Feed) -> list[dict]:
    key = _key(feed)
    if not key:
        return []
    response = httpx.get(
        "https://api.abuseipdb.com/api/v2/blacklist",
        headers={"Key": key, "Accept": "application/json"},
        params={"confidenceMinimum": 90, "limit": 100},
        timeout=10,
    )
    response.raise_for_status()
    return [
        {
            "value": item.get("ipAddress"),
            "type": "ip",
            "description": f"Abuse score {item.get('abuseConfidenceScore')}",
            "source_name": _source(feed),
            "raw": item,
        }
        for item in response.json().get("data", [])
    ]


def _fetch_urlhaus(feed: Feed) -> list[dict]:
    # abuse.ch requires header auth: Auth-Key
    headers = {"Auth-Key": _key(feed)} if _key(feed) else {}
    response = httpx.post(
        "https://urlhaus-api.abuse.ch/v1/urls/recent/", headers=headers, timeout=10
    )
    response.raise_for_status()
    return [
        {
            "value": item.get("url"),
            "type": "url",
            "description": item.get("threat"),
            "source_name": _source(feed),
            "raw": {"tags": item.get("tags"), "url_status": item.get("url_status")},
        }
        for item in response.json().get("urls", [])
    ]


def _describe_sample(item: dict) -> str:
    return f"{item.get('file_type', 'sample')} · {item.get('signature') or 'unknown'}"


def _fetch_malwarebazaar(feed: Feed) -> list[dict]:
    headers = {"Auth-Key": _key(feed)} if _key(feed) else {}
    response = httpx.post(
        "https://mb-api.abuse.ch/api/v1/",
        headers=headers,
        data={"query": "get_recent", "selector": "time"},
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    items = payload.get("data") or [] if isinstance(payload, dict) else []
    return [
        {
            "value": item.get("sha256_hash"),
            "type": "hash",
            "description": _describe_sample(item),
            "source_name": _source(feed),
            "raw": {"tags": item.get("tags")},
        }
        for item in items
        if item.get("sha256_hash")
    ]


def _fetch_threatfox(feed: Feed) -> list[dict]:
    headers = {"Auth-Key": _key(feed)} if _key(feed) else {}
    response = httpx.post(
        "https://threatfox-api.abuse.ch/api/v1/",
        headers=headers,
        json={"query": "get_iocs", "days": 1},
        timeout=10,
    )
    response.raise_for_status()
    records = []
    for item in response.json().get("data", []) or []:
        value = item.get("ioc", "")
        if value.count(":") == 1 and item.get("ioc_type", "").startswith("ip"):
            value = value.split(":")[0]  # strip port
        records.append(
            {
                "value": value,
                "type": None,
                "description": item.get("malware_printable") or item.get("threat_type"),
                "source_name": _source(feed),
                "raw": {
                    "ioc_type": item.get("ioc_type"),
                    "confidence": item.get("confidence_level"),
                },
            }
        )
    return records


def _fetch_feodo(feed: Feed) -> list[dict]:
    headers = {"Auth-Key": _key(feed)} if _key(feed) else {}
    response = httpx.get(
        "https://feodotracker.abuse.ch/downloads/ipblocklist.json",
        headers=headers,
        timeout=10,
        follow_redirects=True,
    )
    response.raise_for_status()
    return [
        {
            "value": item.get("ip_address"),
            "type": "ip",
            "description": f"Feodo C2 ({item.get('malware', 'unknown')})",
            "source_name": _source(feed),
            "raw": item,
        }
        for item in response.json()
    ]


def _fetch_cisa_kev(feed: Feed) -> list[dict]:
    response = httpx.get(
        "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
        timeout=15,
        follow_redirects=True,
    )
    response.raise_for_status()
    return [
        {
            "value": item.get("cveID"),
            "type": "cve",
            "description": item.get("vulnerabilityName"),
            "source_name": _source(feed),
            "raw": {"vendor": item.get("vendorProject"), "product": item.get("product")},
        }
        for item in response.json().get("vulnerabilities", [])
    ]


ADAPTERS = {
    "otx": _fetch_otx,
    "abuseipdb": _fetch_abuseipdb,
    "urlhaus": _fetch_urlhaus,
    "malwarebazaar": _fetch_malwarebazaar,
    "threatfox": _fetch_threatfox,
    "feodo": _fetch_feodo,
    "cisa_kev": _fetch_cisa_kev,
}


def synthetic_records(feed: Feed, count: int = 6) -> list[dict]:
    """Deterministic demo IOCs so the pipeline works without API keys."""
    hour = f"{feed.name}:{datetime.now(UTC):%Y-%m-%dT%H}"
    records: list[dict] = []
    for i in range(count):
        digest = hashlib.sha256(f"{hour}:{i}".encode()).hexdigest()
        n = int(digest[:8], 16)
        kind = i % 5
        if kind == 0:
            first = [45, 91, 103, 185, 193][n % 5]
            value = f"{first}.{n % 256}.{(n >> 8) % 256}.{((n >> 16) % 254) + 1}"
            itype = "ip"
        elif kind == 1:
            prefix = ["c2", "login", "cdn", "mail"][n % 4]
            suffix = ["malware-c2.net", "phish-login.org", "bad-host.io"][(n >> 4) % 3]
            value = f"{prefix}-{n % 10000}.{suffix}"
            itype = "domain"
        elif kind == 2:
            host = f"cdn-{(n % 900) + 100}.malware-c2.net"
            value = f"http://{host}/payload/{(n % 900) + 100}.bin"
            itype = "url"
        elif kind == 3:
            value = hashlib.sha256(f"{hour}:{i}:hash".encode()).hexdigest()
            itype = "hash"
        else:
            value = f"CVE-2024-{(n % 9000) + 1000}"
            itype = "cve"
        records.append(
            {
                "value": value,
                "type": itype,
                "description": f"Synthetic demo IOC from {feed.name}",
                "source_name": f"{feed.name} (demo)",
                "raw": {"synthetic": True},
            }
        )
    return records


def fetch_feed_records(feed: Feed) -> list[dict]:
    adapter = ADAPTERS.get(feed.feed_type)
    records: list[dict] = []
    if adapter is not None:
        try:
            records = adapter(feed)
        except Exception as exc:  # noqa: BLE001 - a feed outage must not break ingestion
            logger.warning("feed %s fetch failed: %s", feed.name, exc)
            records = []
    if not records:
        records = synthetic_records(feed)
    return records


def ingest_records(db: Session, feed: Feed, records: list[dict]) -> dict:
    """Run the full pipeline for a batch. Commits and publishes alerts itself."""
    stats = {"received": len(records), "created": 0, "merged": 0, "alerts": 0, "errors": 0}
    new_alerts = []

    for record in records:
        try:
            with db.begin_nested():
                value = record.get("value")
                if not value:
                    stats["errors"] += 1
                    continue
                normalised = normalise_indicator(value, record.get("type"))
                if normalised is None:
                    stats["errors"] += 1
                    continue
                itype, canonical = normalised

                indicator, created = dedupe.find_or_create_indicator(
                    db,
                    value=canonical,
                    itype=itype,
                    source_name=record.get("source_name") or _source(feed),
                    source_url=record.get("source_url"),
                    feed=feed,
                    raw_data=record.get("raw") or {},
                    description=record.get("description"),
                )

                enrichment = enrich_indicator(indicator)
                indicator.severity_score = score_indicator(
                    reputation=enrichment["reputation"],
                    confidence=indicator.confidence or 50.0,
                    last_seen=indicator.last_seen,
                    sightings=enrichment["sightings"],
                )
                if enrichment.get("country"):
                    indicator.country = enrichment["country"]

                now = datetime.now(UTC)
                for provider, payload in enrichment["providers"].items():
                    cutoff = now - enrichment_ttl(provider)
                    recent = db.scalar(
                        select(Enrichment.id)
                        .where(
                            Enrichment.indicator_id == indicator.id,
                            Enrichment.provider == provider,
                            Enrichment.fetched_at >= cutoff,
                        )
                        .limit(1)
                    )
                    if recent is None:
                        db.add(
                            Enrichment(
                                indicator_id=indicator.id,
                                provider=provider,
                                data=payload,
                                fetched_at=now,
                                expires_at=now + enrichment_ttl(provider),
                            )
                        )

                db.flush()
                index_indicator(indicator)
                new_alerts.extend(correlate(db, indicator))
                stats["created" if created else "merged"] += 1
        except Exception as exc:  # noqa: BLE001 - one bad record should not kill the batch
            logger.warning("ingest record failed (%s): %s", record.get("value"), exc)
            stats["errors"] += 1

    feed.last_polled_at = datetime.now(UTC)
    feed.last_status = "success"
    feed.last_error = None
    db.commit()

    for alert in new_alerts:
        indicator = db.get(Indicator, alert.indicator_id)
        if indicator is not None:
            publish_alert(alert_payload(alert, indicator))
    stats["alerts"] = len(new_alerts)
    return stats
