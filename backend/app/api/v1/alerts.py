import math
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, require_permissions
from app.db.session import get_db
from app.models.alerts import Alert, AlertRule
from app.models.users import User
from app.schemas.alert import AlertOut, AlertRuleCreate, AlertRuleOut, AlertUpdate
from app.schemas.common import Page
from app.services.audit import record_audit

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=Page[AlertOut])
def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    status: str | None = None,
    severity: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("alerts:read")),
) -> Page[AlertOut]:
    stmt = select(Alert)
    if status:
        stmt = stmt.where(Alert.status == status)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    stmt = stmt.order_by(Alert.created_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return Page[AlertOut](
        items=[AlertOut.model_validate(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if page_size else 0,
    )


@router.get("/rules", response_model=list[AlertRuleOut])
def list_rules(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("alerts:read")),
) -> list[AlertRuleOut]:
    rules = db.scalars(select(AlertRule).order_by(AlertRule.created_at.desc())).all()
    return [AlertRuleOut.model_validate(r) for r in rules]


@router.post("/rules", response_model=AlertRuleOut, status_code=201)
def create_rule(
    payload: AlertRuleCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("alerts:write")),
) -> AlertRuleOut:
    rule = AlertRule(**payload.model_dump())
    db.add(rule)
    record_audit(
        db,
        actor=user,
        action="alert_rule.create",
        resource_type="alert_rule",
        details={"name": payload.name},
        **client_meta(request),
    )
    db.commit()
    db.refresh(rule)
    return AlertRuleOut.model_validate(rule)


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert(
    alert_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("alerts:read")),
) -> AlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return AlertOut.model_validate(alert)


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: uuid.UUID,
    payload: AlertUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("alerts:write")),
) -> AlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    now = datetime.now(UTC)
    if payload.status:
        alert.status = payload.status
        if payload.status == "acknowledged":
            alert.acknowledged_at = now
        elif payload.status == "resolved":
            alert.resolved_at = now
    if payload.assigned_to is not None:
        alert.assigned_to = payload.assigned_to
    record_audit(
        db,
        actor=user,
        action="alert.update",
        resource_type="alert",
        resource_id=alert.id,
        details=payload.model_dump(exclude_unset=True, mode="json"),
        **client_meta(request),
    )
    db.commit()
    db.refresh(alert)
    return AlertOut.model_validate(alert)


@router.post("/{alert_id}/ack", response_model=AlertOut)
def acknowledge_alert(
    alert_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("alerts:write")),
) -> AlertOut:
    return update_alert(alert_id, AlertUpdate(status="acknowledged"), request, db, user)


@router.post("/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("alerts:write")),
) -> AlertOut:
    return update_alert(alert_id, AlertUpdate(status="resolved"), request, db, user)
