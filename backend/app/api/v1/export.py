from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.indicators import Indicator
from app.models.users import User
from app.services.export import indicators_to_csv, indicators_to_stix

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/stix")
def export_stix(
    min_score: float = Query(0, ge=0, le=100),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("export:read")),
):
    indicators = db.scalars(
        select(Indicator)
        .where(Indicator.severity_score >= min_score)
        .order_by(Indicator.severity_score.desc())
        .limit(limit)
    ).all()
    bundle = indicators_to_stix(list(indicators))
    return JSONResponse(
        bundle,
        headers={"Content-Disposition": 'attachment; filename="threatlens-stix.json"'},
    )


@router.get("/csv")
def export_csv(
    min_score: float = Query(0, ge=0, le=100),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("export:read")),
) -> Response:
    indicators = db.scalars(
        select(Indicator)
        .where(Indicator.severity_score >= min_score)
        .order_by(Indicator.severity_score.desc())
        .limit(limit)
    ).all()
    content = indicators_to_csv(list(indicators))
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="threatlens-indicators.csv"'},
    )
