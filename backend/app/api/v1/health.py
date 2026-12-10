from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.search import get_client as get_search_client

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    checks = {"db": "error", "redis": "error", "search": "error"}

    try:
        db.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception:  # noqa: BLE001 - report the check as failed
        checks["db"] = "error"

    try:
        import redis as redis_lib

        from app.core.config import settings

        redis_lib.Redis.from_url(settings.REDIS_URL, socket_timeout=1).ping()
        checks["redis"] = "ok"
    except Exception:  # noqa: BLE001 - report the check as failed
        checks["redis"] = "error"

    try:
        client = get_search_client()
        if client is not None and client.ping():
            checks["search"] = "ok"
    except Exception:  # noqa: BLE001 - report the check as failed
        checks["search"] = "error"

    overall = "ok" if all(v == "ok" for v in checks.values()) else "degraded"
    return {"status": overall, **checks, "version": "1.0.0"}
