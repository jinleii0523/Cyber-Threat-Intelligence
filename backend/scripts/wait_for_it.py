"""Wait for Postgres, Redis and OpenSearch before starting the API/worker.

Exit code 1 when any dependency could not be reached within WAIT_TIMEOUT seconds.
The container entrypoint tolerates failure (`|| true`) so the app can still start
and report degraded health instead of crash-looping.
"""

import os
import socket
import sys
import time
from urllib.parse import urlsplit

from app.core.config import settings

DEFAULT_PORTS = {"postgresql": 5432, "postgres": 5432, "redis": 6379, "http": 80, "https": 443}


def wait_tcp(name: str, url: str, timeout: float) -> bool:
    parts = urlsplit(url)
    host = parts.hostname or "localhost"
    port = parts.port or DEFAULT_PORTS.get(parts.scheme, 0)
    if not port:
        print(f"[wait] {name}: cannot derive port from {url!r}, skipping")
        return True

    deadline = time.monotonic() + timeout
    attempt = 0
    while time.monotonic() < deadline:
        attempt += 1
        try:
            with socket.create_connection((host, port), timeout=2):
                print(f"[wait] {name} ready at {host}:{port} (attempt {attempt})")
                return True
        except OSError:
            time.sleep(1.5)
    print(f"[wait] {name} NOT reachable at {host}:{port} after {timeout}s", file=sys.stderr)
    return False


def main() -> int:
    timeout = float(os.getenv("WAIT_TIMEOUT", "120"))
    services = [
        ("postgres", settings.DATABASE_URL),
        ("redis", settings.REDIS_URL),
        ("opensearch", settings.OPENSEARCH_URL),
    ]
    results = [wait_tcp(name, url, timeout) for name, url in services]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
