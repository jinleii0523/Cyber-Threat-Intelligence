from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.indicators import Indicator
from app.models.users import User
from app.schemas.indicator import IndicatorSummary
from app.services.enrichment import enrich_indicator
from app.services.normalise import detect_type, normalise_indicator

router = APIRouter(prefix="/domains", tags=["enrichment"])


@router.get("/{domain}")
def domain_analysis(
    domain: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> dict:
    if detect_type(domain) is None:
        raise HTTPException(status_code=422, detail="Invalid domain")
    normalised = normalise_indicator(domain)
    canonical = normalised[1] if normalised else domain.lower()

    indicator = Indicator(value=canonical, type="domain", confidence=50.0)
    enrichment = enrich_indicator(indicator)

    related = db.scalars(
        select(Indicator)
        .where(or_(Indicator.value == canonical, Indicator.value.ilike(f"%{canonical}%")))
        .order_by(Indicator.severity_score.desc())
        .limit(20)
    ).all()
    return {
        "value": canonical,
        "type": "domain",
        **enrichment,
        "related_indicators": [
            IndicatorSummary.model_validate(i).model_dump(mode="json") for i in related
        ],
    }


@router.get("", include_in_schema=False)
def domains_root(
    q: str = Query(""),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> list[IndicatorSummary]:
    rows = db.scalars(
        select(Indicator)
        .where(Indicator.type == "domain", Indicator.value.ilike(f"%{q}%"))
        .limit(50)
    ).all()
    return [IndicatorSummary.model_validate(i) for i in rows]
