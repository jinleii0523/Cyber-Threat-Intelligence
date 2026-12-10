import re

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_permissions
from app.models.indicators import Indicator
from app.models.users import User
from app.services.enrichment import enrich_indicator

router = APIRouter(prefix="/hash", tags=["enrichment"])

_HASH_RE = re.compile(r"^(?:[a-fA-F0-9]{32}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64})$")


@router.get("/{file_hash}")
def hash_lookup(
    file_hash: str,
    _: User = Depends(require_permissions("indicators:read")),
) -> dict:
    if not _HASH_RE.match(file_hash):
        raise HTTPException(status_code=422, detail="Expected MD5, SHA-1 or SHA-256 hex digest")
    canonical = file_hash.lower()
    indicator = Indicator(value=canonical, type="hash", confidence=50.0)
    data = enrich_indicator(indicator)
    return {"value": canonical, "type": "hash", **data}
