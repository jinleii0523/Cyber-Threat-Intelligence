from app.models.indicators import Indicator
from app.services import enrichment
from app.services import search as search_service
from app.services.search import reset_client


class FakeCache:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key: str):
        return self.store.get(key)

    def setex(self, key: str, ttl: int, value: str) -> None:
        self.store[key] = value


def test_cache_roundtrip(monkeypatch):
    cache = FakeCache()
    monkeypatch.setattr(enrichment, "get_cache", lambda: cache)
    enrichment._cache_set("k", {"a": 1}, 60)
    assert enrichment._cache_get("k") == {"a": 1}
    assert enrichment._cache_get("missing") is None


def test_cache_handles_bad_json_and_missing_cache(monkeypatch):
    class BadCache:
        def get(self, key):
            return b"not-json"

    monkeypatch.setattr(enrichment, "get_cache", lambda: BadCache())
    assert enrichment._cache_get("k") is None

    monkeypatch.setattr(enrichment, "get_cache", lambda: None)
    assert enrichment._cache_get("k") is None
    assert enrichment._cache_set("k", {}, 1) is None


def test_cached_hit_and_miss(monkeypatch):
    monkeypatch.setattr(enrichment, "_cache_get", lambda key: {"provider": "otx", "reputation": 1})
    hit = enrichment._cached("otx", "example.com", lambda value: {"provider": "otx"})
    assert hit["cached"] is True

    written = []
    monkeypatch.setattr(enrichment, "_cache_get", lambda key: None)
    monkeypatch.setattr(enrichment, "_cache_set", lambda key, value, ttl: written.append(key))
    miss = enrichment._cached(
        "otx", "example.com", lambda value: {"provider": "otx", "reputation": 7}
    )
    assert miss["reputation"] == 7
    assert written == ["enrich:otx:example.com"]


def test_abuseipdb_success_and_failure(monkeypatch):
    monkeypatch.setattr(enrichment.settings, "ABUSEIPDB_API_KEY", "key")
    monkeypatch.setattr(
        enrichment,
        "_http_json",
        lambda *a, **k: {
            "data": {"abuseConfidenceScore": 91, "countryCode": "US", "totalReports": 4}
        },
    )
    data = enrichment._abuseipdb("1.2.3.4")
    assert data["abuse_confidence"] == 91
    assert data["country"] == "US"

    def boom(*a, **k):
        raise RuntimeError("provider down")

    monkeypatch.setattr(enrichment, "_http_json", boom)
    fallback = enrichment._abuseipdb("1.2.3.4")
    assert fallback["synthetic"] is True


def test_greynoise_success(monkeypatch):
    monkeypatch.setattr(enrichment.settings, "GREYNOISE_API_KEY", "key")
    monkeypatch.setattr(
        enrichment,
        "_http_json",
        lambda *a, **k: {"classification": "malicious", "noise": True, "riot": False},
    )
    data = enrichment._greynoise("1.2.3.4")
    assert data["classification"] == "malicious"


def test_virustotal_success(monkeypatch):
    monkeypatch.setattr(enrichment.settings, "VIRUSTOTAL_API_KEY", "key")
    monkeypatch.setattr(
        enrichment,
        "_http_json",
        lambda *a, **k: {
            "data": {
                "attributes": {
                    "last_analysis_stats": {"malicious": 6, "suspicious": 2, "harmless": 12}
                }
            }
        },
    )
    data = enrichment._virustotal_hash("a" * 64)
    assert data["malicious"] == 6


def test_otx_and_shodan_success(monkeypatch):
    monkeypatch.setattr(enrichment.settings, "OTX_API_KEY", "key")
    monkeypatch.setattr(
        enrichment, "_http_json", lambda *a, **k: {"pulse_info": {"count": 3}, "reputation": 2}
    )
    assert enrichment._otx("example.com")["pulse_count"] == 3

    monkeypatch.setattr(enrichment.settings, "SHODAN_API_KEY", "key")
    monkeypatch.setattr(
        enrichment,
        "_http_json",
        lambda *a, **k: {"ports": [80, 443], "org": "Evil Corp", "country_code": "NL"},
    )
    assert enrichment._shodan("1.2.3.4")["org"] == "Evil Corp"


def test_as_reputation_branches():
    assert enrichment._as_reputation({"reputation": 42}) == 42.0
    assert enrichment._as_reputation({"abuse_confidence": 77}) == 77.0
    assert enrichment._as_reputation({"malicious": 5, "suspicious": 0, "harmless": 5}) == 50.0
    assert enrichment._as_reputation({"classification": "malicious"}) == 90.0
    assert enrichment._as_reputation({}) == 50.0
    assert enrichment._as_reputation({"malicious": 0, "suspicious": 0, "harmless": 0}) == 0.0


def test_enrich_indicator_by_type(monkeypatch):
    monkeypatch.setattr(
        enrichment,
        "_cached",
        lambda provider, value, fetch: {
            "provider": provider,
            "reputation": 60,
            "sightings": 2,
            "country": "DE",
        },
    )
    ip = Indicator(value="1.2.3.4", type="ip")
    assert set(enrichment.enrich_indicator(ip)["providers"]) == {"abuseipdb", "greynoise", "shodan"}

    email = Indicator(value="a@example.com", type="email")
    assert set(enrichment.enrich_indicator(email)["providers"]) == {"otx"}

    url = Indicator(value="http://example.com/x", type="url")
    assert set(enrichment.enrich_indicator(url)["providers"]) == {"otx"}

    cve = Indicator(value="CVE-2024-1", type="cve")
    assert enrichment.enrich_indicator(cve)["providers"] == {}


class FakeIndices:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.created = False

    def exists(self, index):
        if self.fail:
            raise RuntimeError("opensearch down")
        return False

    def create(self, index, body):
        self.created = True


class FakeSearchClient:
    def __init__(self, fail: bool = False) -> None:
        self.indices = FakeIndices(fail=fail)

    def index(self, **kwargs):
        return {"result": "created"}

    def search(self, **kwargs):
        return {"hits": {"total": {"value": 0}, "hits": []}, "aggregations": {}}


def test_search_service_with_fake_client(monkeypatch):
    reset_client()
    fake = FakeSearchClient()
    monkeypatch.setattr(search_service, "get_client", lambda: fake)
    assert search_service.ensure_index() is True
    assert fake.indices.created is True

    indicator = Indicator(value="1.2.3.4", type="ip", severity_score=10, confidence=50)
    assert search_service.index_indicator(indicator) is True
    assert search_service.search_indicators("1.2") == {
        "hits": {"total": {"value": 0}, "hits": []},
        "aggregations": {},
    }


def test_search_service_handles_client_errors(monkeypatch):
    reset_client()
    monkeypatch.setattr(search_service, "get_client", lambda: FakeSearchClient(fail=True))
    assert search_service.ensure_index() is False
