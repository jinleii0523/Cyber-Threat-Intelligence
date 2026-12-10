from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.indicators import Indicator, Tag, indicator_tags
from app.models.users import User
from app.schemas.indicator import IndicatorSummary, SearchFacet, SearchResponse
from app.services.search import search_indicators as os_search

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResponse)
def search(
    q: str = "",
    itype: str | None = Query(None, alias="type"),
    min_score: float | None = Query(None, ge=0, le=100),
    size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> SearchResponse:
    # 1) Try OpenSearch (sub-second faceted search).
    result = os_search(q, itype=itype, min_score=min_score, size=size)
    if result is not None:
        hits = result.get("hits", {})
        items = []
        for hit in hits.get("hits", []):
            source = hit.get("_source", {})
            items.append(
                IndicatorSummary(
                    id=hit["_id"],
                    value=source.get("value", ""),
                    type=source.get("type", ""),
                    severity_score=source.get("severity_score", 0.0),
                    confidence=source.get("confidence", 0.0),
                    last_seen=source.get("last_seen") or datetime.now(UTC),
                )
            )
        facets = [
            SearchFacet(
                name=name,
                counts={bucket["key"]: bucket["doc_count"] for bucket in agg.get("buckets", [])},
            )
            for name, agg in result.get("aggregations", {}).items()
        ]
        total = hits.get("total", {})
        total = total.get("value", 0) if isinstance(total, dict) else total
        return SearchResponse(query=q, total=total, items=items, facets=facets)

    # 2) SQL fallback (OpenSearch unavailable).
    stmt = select(Indicator)
    if itype:
        stmt = stmt.where(Indicator.type == itype)
    if min_score is not None:
        stmt = stmt.where(Indicator.severity_score >= min_score)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(Indicator.value.ilike(pattern), Indicator.description.ilike(pattern)))
    stmt = stmt.order_by(Indicator.severity_score.desc(), Indicator.last_seen.desc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.limit(size)).all()

    type_counts = dict(
        db.execute(select(Indicator.type, func.count()).group_by(Indicator.type)).all()
    )
    tag_rows = db.execute(
        select(Tag.name, func.count())
        .join(indicator_tags, indicator_tags.c.tag_id == Tag.id)
        .group_by(Tag.name)
        .order_by(func.count().desc())
        .limit(20)
    ).all()
    facets = [
        SearchFacet(name="types", counts=type_counts),
        SearchFacet(name="tags", counts={name: count for name, count in tag_rows}),
    ]
    return SearchResponse(
        query=q,
        total=total,
        items=[IndicatorSummary.model_validate(i) for i in rows],
        facets=facets,
    )
