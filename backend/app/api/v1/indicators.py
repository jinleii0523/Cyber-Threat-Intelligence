import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, require_permissions
from app.db.session import get_db
from app.models.enums import IndicatorType
from app.models.indicators import Indicator, IndicatorRelationship, Tag
from app.models.users import User
from app.schemas.common import Page
from app.schemas.indicator import IndicatorCreate, IndicatorOut, IndicatorSummary, IndicatorUpdate
from app.services.audit import record_audit
from app.services.dedupe import find_or_create_indicator
from app.services.normalise import normalise_indicator
from app.services.scoring import score_indicator

router = APIRouter(prefix="/indicators", tags=["indicators"])


def _get_or_create_tag(db: Session, name: str) -> Tag:
    tag = db.scalar(select(Tag).where(Tag.name == name.strip().lower()))
    if tag is None:
        tag = Tag(name=name.strip().lower())
        db.add(tag)
        db.flush()
    return tag


def _paginate(db: Session, stmt, page: int, page_size: int) -> tuple[list, int, int]:
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return items, total, math.ceil(total / page_size) if page_size else 0


@router.get("", response_model=Page[IndicatorOut])
def list_indicators(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    itype: str | None = Query(None, alias="type"),
    min_score: float | None = Query(None, ge=0, le=100),
    q: str | None = None,
    active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> Page[IndicatorOut]:
    stmt = select(Indicator)
    if itype:
        stmt = stmt.where(Indicator.type == itype)
    if min_score is not None:
        stmt = stmt.where(Indicator.severity_score >= min_score)
    if active is not None:
        stmt = stmt.where(Indicator.is_active == active)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(Indicator.value.ilike(pattern), Indicator.description.ilike(pattern)))
    stmt = stmt.order_by(Indicator.severity_score.desc(), Indicator.last_seen.desc())
    items, total, pages = _paginate(db, stmt, page, page_size)
    return Page[IndicatorOut](
        items=[IndicatorOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.post("", response_model=IndicatorOut, status_code=status.HTTP_201_CREATED)
def create_indicator(
    payload: IndicatorCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("indicators:write")),
) -> IndicatorOut:
    normalised = normalise_indicator(payload.value, payload.type)
    if normalised is None:
        raise HTTPException(
            status_code=422,
            detail="Unrecognised indicator value; supply a value or valid type",
        )
    itype, value = normalised
    indicator, created = find_or_create_indicator(
        db,
        value=value,
        itype=itype,
        source_name=payload.source_name,
        description=payload.description,
        confidence=payload.confidence,
    )
    if payload.description:
        indicator.description = payload.description
    indicator.severity_score = score_indicator(
        confidence=indicator.confidence,
        last_seen=indicator.last_seen,
    )
    for tag_name in payload.tags:
        tag = _get_or_create_tag(db, tag_name)
        if tag not in indicator.tags:
            indicator.tags.append(tag)

    record_audit(
        db,
        actor=user,
        action="indicator.create" if created else "indicator.update",
        resource_type="indicator",
        resource_id=indicator.id,
        details={"value": value, "type": itype},
        **client_meta(request),
    )
    db.commit()
    db.refresh(indicator)
    return IndicatorOut.model_validate(indicator)


@router.get("/{indicator_id}", response_model=IndicatorOut)
def get_indicator(
    indicator_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> IndicatorOut:
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicator not found")
    return IndicatorOut.model_validate(indicator)


@router.patch("/{indicator_id}", response_model=IndicatorOut)
def update_indicator(
    indicator_id: uuid.UUID,
    payload: IndicatorUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("indicators:write")),
) -> IndicatorOut:
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicator not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(indicator, field, value)
    record_audit(
        db,
        actor=user,
        action="indicator.update",
        resource_type="indicator",
        resource_id=indicator.id,
        details={"fields": list(updates)},
        **client_meta(request),
    )
    db.commit()
    db.refresh(indicator)
    return IndicatorOut.model_validate(indicator)


@router.delete("/{indicator_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_indicator(
    indicator_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("indicators:delete")),
) -> None:
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicator not found")
    record_audit(
        db,
        actor=user,
        action="indicator.delete",
        resource_type="indicator",
        resource_id=indicator.id,
        details={"value": indicator.value, "type": indicator.type},
        **client_meta(request),
    )
    db.delete(indicator)
    db.commit()


@router.get("/{indicator_id}/related", response_model=list[IndicatorSummary])
def related_indicators(
    indicator_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("indicators:read")),
) -> list[IndicatorSummary]:
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicator not found")
    relations = db.scalars(
        select(IndicatorRelationship).where(
            or_(
                IndicatorRelationship.source_indicator_id == indicator_id,
                IndicatorRelationship.target_indicator_id == indicator_id,
            )
        )
    ).all()
    related_ids = {
        r.target_indicator_id if r.source_indicator_id == indicator_id else r.source_indicator_id
        for r in relations
    }
    if not related_ids:
        return []
    related = db.scalars(select(Indicator).where(Indicator.id.in_(related_ids))).all()
    return [IndicatorSummary.model_validate(i) for i in related]


# Keep the enum import meaningful for OpenAPI consumers / validation elsewhere.
INDICATOR_TYPES = [t.value for t in IndicatorType]
