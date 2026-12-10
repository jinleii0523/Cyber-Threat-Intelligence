"""Redis-backed fixed-window rate limiting with an in-memory fallback."""

import time
from collections import defaultdict
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import settings

try:  # redis is optional for unit tests
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None


class RateLimiter:
    def __init__(self, limit: int = 120, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._memory: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()
        self._client = None

    def _redis(self):
        if self._client is None and redis_lib is not None:
            try:
                self._client = redis_lib.Redis.from_url(settings.REDIS_URL, socket_timeout=0.5)
                self._client.ping()
            except Exception:  # noqa: BLE001 - fall back to memory
                self._client = None
        return self._client

    def check(self, key: str) -> tuple[bool, int]:
        client = self._redis()
        if client is not None:
            bucket = f"ratelimit:{key}:{int(time.time()) // self.window}"
            try:
                count = client.incr(bucket)
                if count == 1:
                    client.expire(bucket, self.window)
                return count <= self.limit, max(self.limit - count, 0)
            except Exception:  # noqa: BLE001 - fall back to in-memory limiting
                self._client = None

        now = time.time()
        with self._lock:
            hits = [t for t in self._memory[key] if now - t < self.window]
            hits.append(now)
            self._memory[key] = hits
            return len(hits) <= self.limit, max(self.limit - len(hits), 0)


_limiter = RateLimiter()


async def rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    allowed, remaining = _limiter.check(client)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": "60", "X-RateLimit-Remaining": "0"},
        )
    request.state.rate_limit_remaining = remaining
