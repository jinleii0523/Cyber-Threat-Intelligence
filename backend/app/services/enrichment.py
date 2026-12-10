"""Enrichment providers with Redis caching and deterministic offline fallbacks.

Every provider call is cached with a TTL sized to its rate limit (PRD §15).
When an API key is missing or the provider fails, synthetic-but-deterministic
data is returned so the whole pipeline stays demonstrable offline.
"""

import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import redis as redis_lib

from app.core.config import settings
from app.models.indicators import Indicator

logger = logging.getLogger(__name__)

CACHE_TTL = {
    "abuseipdb": 12 * 3600,
    "greynoise": 12 * 3600,
    "virustotal": 24 * 3600,
    "otx": 6 * 3600,
    "shodan": 24 * 3600,
    "synthetic": 3600,
}

_COUNTRIES = ["RU", "CN", "US", "BR", "IN", "DE", "NL", "IR", "KP", "VN"]
_ASNS = ["AS4134", "AS4837", "AS16509", "AS14061", "AS9009", "AS24940"]

_redis_client = None
_redis_checked = False


def get_cache():
    global _redis_client, _redis_checked
    if not _redis_checked:
        _redis_checked = True
        try:
            client = redis_lib.Redis.from_url(settings.REDIS_URL, socket_timeout=1)
            client.ping()
            _redis_client = client
        except Exception:  # noqa: BLE001 - cache is optional
            _redis_client = None
    return _redis_client


def _cache_get(key: str) -> dict | None:
    cache = get_cache()
    if cache is None:
        return None
    try:
        raw = cache.get(key)
        return json.loads(raw) if raw else None
    except Exception:  # noqa: BLE001
        return None


def _cache_set(key: str, value: dict, ttl: int) -> None:
    cache = get_cache()
    if cache is None:
        return
    try:
        cache.setex(key, ttl, json.dumps(value, default=str))
    except Exception:  # noqa: BLE001 - cache writes are best-effort
        logger.debug("enrichment cache write failed", exc_info=True)


def _stable_int(seed: str, low: int, high: int) -> int:
    digest = hashlib.sha256(seed.encode()).hexdigest()
    return low + int(digest[:8], 16) % (high - low + 1)


def _synthetic(kind: str, value: str) -> dict:
    return {
        "provider": kind,
        "synthetic": True,
        "reputation": _stable_int(f"{kind}:{value}", 10, 95),
        "country": _COUNTRIES[_stable_int(value, 0, len(_COUNTRIES) - 1)],
        "asn": _ASNS[_stable_int(value + kind, 0, len(_ASNS) - 1)],
        "sightings": _stable_int(value + kind, 0, 12),
    }


def _http_json(url: str, *, headers=None, params=None, data=None, json_body=None) -> dict:
    response = httpx.request(
        "POST" if (data or json_body) else "GET",
        url,
        headers=headers,
        params=params,
        data=data,
        json=json_body,
        timeout=8,
    )
    response.raise_for_status()
    return response.json()


def _abuseipdb(ip: str) -> dict:
    if not settings.ABUSEIPDB_API_KEY:
        return _synthetic("abuseipdb", ip)
    try:
        payload = _http_json(
            "https://api.abuseipdb.com/api/v2/check",
            headers={"Key": settings.ABUSEIPDB_API_KEY, "Accept": "application/json"},
            params={"ipAddress": ip, "maxAgeInDays": 90},
        )
        d = payload.get("data", {})
        return {
            "provider": "abuseipdb",
            "abuse_confidence": d.get("abuseConfidenceScore", 0),
            "country": d.get("countryCode"),
            "total_reports": d.get("totalReports", 0),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("abuseipdb failed for %s: %s", ip, exc)
        return _synthetic("abuseipdb", ip)


def _greynoise(ip: str) -> dict:
    if not settings.GREYNOISE_API_KEY:
        return _synthetic("greynoise", ip)
    try:
        payload = _http_json(
            f"https://api.greynoise.io/v3/community/{ip}",
            headers={"key": settings.GREYNOISE_API_KEY},
        )
        return {
            "provider": "greynoise",
            "classification": payload.get("classification"),
            "noise": payload.get("noise", False),
            "riot": payload.get("riot", False),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("greynoise failed for %s: %s", ip, exc)
        return _synthetic("greynoise", ip)


def _virustotal_hash(file_hash: str) -> dict:
    if not settings.VIRUSTOTAL_API_KEY:
        return _synthetic("virustotal", file_hash)
    try:
        payload = _http_json(
            f"https://www.virustotal.com/api/v3/files/{file_hash}",
            headers={"x-apikey": settings.VIRUSTOTAL_API_KEY},
        )
        stats = payload.get("data", {}).get("attributes", {}).get("last_analysis_stats", {})
        return {
            "provider": "virustotal",
            "malicious": stats.get("malicious", 0),
            "suspicious": stats.get("suspicious", 0),
            "harmless": stats.get("harmless", 0),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("virustotal failed for %s: %s", file_hash, exc)
        return _synthetic("virustotal", file_hash)


def _otx(domain: str) -> dict:
    if not settings.OTX_API_KEY:
        return _synthetic("otx", domain)
    try:
        payload = _http_json(
            f"https://otx.alienvault.com/api/v1/indicators/domain/{domain}/general",
            headers={"X-OTX-API-KEY": settings.OTX_API_KEY},
        )
        return {
            "provider": "otx",
            "pulse_count": payload.get("pulse_info", {}).get("count", 0),
            "reputation": payload.get("reputation", 0),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("otx failed for %s: %s", domain, exc)
        return _synthetic("otx", domain)


def _shodan(ip: str) -> dict:
    if not settings.SHODAN_API_KEY:
        return _synthetic("shodan", ip)
    try:
        payload = _http_json(
            f"https://api.shodan.io/shodan/host/{ip}",
            params={"key": settings.SHODAN_API_KEY},
        )
        return {
            "provider": "shodan",
            "ports": payload.get("ports", [])[:20],
            "org": payload.get("org"),
            "country": payload.get("country_code"),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("shodan failed for %s: %s", ip, exc)
        return _synthetic("shodan", ip)


def _cached(provider: str, value: str, fetch) -> dict:
    key = f"enrich:{provider}:{value}"
    cached = _cache_get(key)
    if cached is not None:
        cached["cached"] = True
        return cached
    result = fetch(value)
    _cache_set(key, result, CACHE_TTL.get(provider, 3600))
    return result


def _as_reputation(provider_data: dict) -> float:
    if "reputation" in provider_data:
        return float(provider_data["reputation"])
    if "abuse_confidence" in provider_data:
        return float(provider_data["abuse_confidence"])
    if "malicious" in provider_data:
        total = (
            provider_data.get("malicious", 0)
            + provider_data.get("suspicious", 0)
            + provider_data.get("harmless", 0)
        )
        return float(provider_data["malicious"] / max(total, 1) * 100)
    if provider_data.get("classification") == "malicious":
        return 90.0
    return 50.0


def enrich_indicator(indicator: Indicator) -> dict:
    """Return {"providers": {...}, "reputation": float, "sightings": int, "country": str}."""
    providers: dict[str, dict] = {}
    value = indicator.value

    if indicator.type == "ip":
        providers["abuseipdb"] = _cached("abuseipdb", value, _abuseipdb)
        providers["greynoise"] = _cached("greynoise", value, _greynoise)
        providers["shodan"] = _cached("shodan", value, _shodan)
    elif indicator.type == "hash":
        providers["virustotal"] = _cached("virustotal", value, _virustotal_hash)
    elif indicator.type in ("domain", "email"):
        providers["otx"] = _cached("otx", value, _otx)
    elif indicator.type == "url":
        domain = urlsplit(value).hostname or value
        providers["otx"] = _cached("otx", domain, _otx)

    reputations = [_as_reputation(p) for p in providers.values()]
    reputation = sum(reputations) / len(reputations) if reputations else 50.0
    sightings = max((p.get("sightings", 0) for p in providers.values()), default=0)
    country = next((p.get("country") for p in providers.values() if p.get("country")), None)
    return {
        "providers": providers,
        "reputation": round(reputation, 1),
        "sightings": int(sightings),
        "country": country,
    }


def enrichment_ttl(provider: str) -> timedelta:
    return timedelta(seconds=CACHE_TTL.get(provider, 3600))


def now_utc() -> datetime:
    return datetime.now(UTC)
