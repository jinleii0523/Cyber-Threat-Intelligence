"""OpenSearch indexing/search with graceful degradation.

The API and workers must keep working when OpenSearch is down (dev laptops,
unit tests), so every function here fails soft and returns None/False.
"""

import logging

from opensearchpy import OpenSearch

from app.core.config import settings
from app.models.indicators import Indicator

logger = logging.getLogger(__name__)

_client = None
_checked = False


def get_client() -> OpenSearch | None:
    global _client, _checked
    if not _checked:
        _checked = True
        try:
            client = OpenSearch(
                hosts=[settings.OPENSEARCH_URL],
                timeout=3,
                max_retries=0,
                retry_on_timeout=False,
            )
            if client.ping():
                _client = client
        except Exception as exc:  # noqa: BLE001
            logger.warning("OpenSearch unavailable: %s", exc)
            _client = None
    return _client


def reset_client() -> None:
    """Test hook: forget the cached client so a new URL can be picked up."""
    global _client, _checked
    _client = None
    _checked = False


def ensure_index() -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        if not client.indices.exists(index=settings.OS_INDEX_INDICATORS):
            client.indices.create(
                index=settings.OS_INDEX_INDICATORS,
                body={
                    "settings": {"number_of_shards": 1, "number_of_replicas": 0},
                    "mappings": {
                        "properties": {
                            "value": {"type": "keyword"},
                            "type": {"type": "keyword"},
                            "severity_score": {"type": "float"},
                            "confidence": {"type": "float"},
                            "country": {"type": "keyword"},
                            "first_seen": {"type": "date"},
                            "last_seen": {"type": "date"},
                            "tags": {"type": "keyword"},
                            "attack_techniques": {"type": "keyword"},
                            "source": {"type": "keyword"},
                            "description": {"type": "text"},
                        }
                    },
                },
            )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("OpenSearch ensure_index failed: %s", exc)
        return False


def indicator_document(indicator: Indicator) -> dict:
    return {
        "value": indicator.value,
        "type": indicator.type,
        "severity_score": indicator.severity_score,
        "confidence": indicator.confidence,
        "country": indicator.country,
        "first_seen": indicator.first_seen,
        "last_seen": indicator.last_seen,
        "tags": [t.name for t in indicator.tags],
        "attack_techniques": [t.technique_id for t in indicator.attack_techniques],
        "source": [s.source_name for s in indicator.sources],
        "description": indicator.description,
    }


def index_indicator(indicator: Indicator) -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        ensure_index()
        client.index(
            index=settings.OS_INDEX_INDICATORS,
            id=str(indicator.id),
            body=indicator_document(indicator),
            refresh=False,
        )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("OpenSearch index failed for %s: %s", indicator.value, exc)
        return False


def search_indicators(
    query: str,
    *,
    itype: str | None = None,
    min_score: float | None = None,
    size: int = 50,
) -> dict | None:
    """Return an OpenSearch response dict, or None when unavailable."""
    client = get_client()
    if client is None:
        return None
    filters: list[dict] = []
    if itype:
        filters.append({"term": {"type": itype}})
    if min_score is not None:
        filters.append({"range": {"severity_score": {"gte": min_score}}})
    body = {
        "size": size,
        "query": {
            "bool": {
                "must": [{"multi_match": {"query": query, "fields": ["value^3", "description"]}}]
                if query
                else [{"match_all": {}}],
                "filter": filters,
            }
        },
        "sort": [{"severity_score": "desc"}, {"last_seen": "desc"}],
        "aggs": {
            "types": {"terms": {"field": "type", "size": 10}},
            "tags": {"terms": {"field": "tags", "size": 20}},
        },
    }
    try:
        return client.search(index=settings.OS_INDEX_INDICATORS, body=body)
    except Exception as exc:  # noqa: BLE001
        logger.warning("OpenSearch search failed: %s", exc)
        return None
