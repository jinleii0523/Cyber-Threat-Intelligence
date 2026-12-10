from fastapi import APIRouter

from app.api.v1 import (
    alerts,
    auth,
    domains,
    export,
    feeds,
    health,
    incidents,
    indicators,
    reports,
    reputation,
    search,
    ws,
)
from app.api.v1 import (
    hash as hash_module,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(indicators.router)
api_router.include_router(search.router)
api_router.include_router(reputation.router)
api_router.include_router(hash_module.router)
api_router.include_router(domains.router)
api_router.include_router(alerts.router)
api_router.include_router(incidents.router)
api_router.include_router(incidents.security_events_router)
api_router.include_router(reports.router)
api_router.include_router(feeds.router)
api_router.include_router(export.router)
api_router.include_router(ws.router)
