"""Redis pub/sub event bus for real-time WebSocket alerts."""

import json
import logging
from collections.abc import AsyncIterator

import redis as redis_lib

from app.core.config import settings

logger = logging.getLogger(__name__)

CHANNEL = "threatlens:alerts"


def publish_alert(payload: dict) -> bool:
    """Publish from sync code (API handlers, Celery workers)."""
    try:
        client = redis_lib.Redis.from_url(settings.REDIS_URL, socket_timeout=1)
        client.publish(CHANNEL, json.dumps(payload, default=str))
        return True
    except Exception as exc:  # noqa: BLE001 - live alerts are best-effort
        logger.warning("publish_alert failed: %s", exc)
        return False


async def alert_stream() -> AsyncIterator[dict]:
    """Async generator consumed by the WebSocket endpoint."""
    import redis.asyncio as aioredis

    client = aioredis.from_url(settings.REDIS_URL, socket_timeout=5)
    pubsub = client.pubsub()
    await pubsub.subscribe(CHANNEL)
    try:
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            try:
                yield json.loads(message["data"])
            except (TypeError, json.JSONDecodeError):
                continue
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.aclose()
        await client.aclose()
