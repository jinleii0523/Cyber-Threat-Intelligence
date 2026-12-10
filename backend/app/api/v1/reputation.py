import ipaddress

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_permissions
from app.models.indicators import Indicator
from app.models.users import User
from app.services.enrichment import enrich_indicator

router = APIRouter(prefix="/reputation", tags=["enrichment"])


@router.get("/ip/{ip}")
def ip_reputation(
    ip: str,
    _: User = Depends(require_permissions("indicators:read")),
) -> dict:
    try:
        canonical = str(ipaddress.ip_address(ip))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid IP address") from exc
    indicator = Indicator(value=canonical, type="ip", confidence=50.0)
    data = enrich_indicator(indicator)
    return {"value": canonical, "type": "ip", **data}
