import math
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, require_permissions
from app.db.session import get_db
from app.models.incidents import Incident, IncidentTimeline, SecurityEvent
from app.models.reports import Report
from app.models.users import User
from app.schemas.common import Page
from app.schemas.incident import (
    IncidentCreate,
    IncidentOut,
    IncidentUpdate,
    SecurityEventOut,
    TimelineCreate,
    TimelineOut,
)
from app.schemas.report import ReportOut
from app.services.audit import record_audit
from app.services.export import generate_pdf, report_path

router = APIRouter(prefix="/incidents", tags=["incidents"])
security_events_router = APIRouter(prefix="/security-events", tags=["incidents"])


@router.get("", response_model=Page[IncidentOut])
def list_incidents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    status: str | None = None,
    severity: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("incidents:read")),
) -> Page[IncidentOut]:
    stmt = select(Incident)
    if status:
        stmt = stmt.where(Incident.status == status)
    if severity:
        stmt = stmt.where(Incident.severity == severity)
    stmt = stmt.order_by(Incident.created_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return Page[IncidentOut](
        items=[IncidentOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if page_size else 0,
    )


@router.post("", response_model=IncidentOut, status_code=201)
def create_incident(
    payload: IncidentCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("incidents:write")),
) -> IncidentOut:
    incident = Incident(
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        assigned_to=payload.assigned_to,
        created_by=user.id,
        status="open",
    )
    db.add(incident)
    db.flush()
    db.add(
        IncidentTimeline(
            incident_id=incident.id,
            entry_type="created",
            content=f"Incident opened by {user.email}",
            actor_id=user.id,
        )
    )
    record_audit(
        db,
        actor=user,
        action="incident.create",
        resource_type="incident",
        resource_id=incident.id,
        details={"title": payload.title, "severity": payload.severity},
        **client_meta(request),
    )
    db.commit()
    db.refresh(incident)
    return IncidentOut.model_validate(incident)


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("incidents:read")),
) -> IncidentOut:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return IncidentOut.model_validate(incident)


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("incidents:write")),
) -> IncidentOut:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(incident, field, value)
    if updates.get("status") == "closed":
        incident.closed_at = datetime.now(UTC)
    record_audit(
        db,
        actor=user,
        action="incident.update",
        resource_type="incident",
        resource_id=incident.id,
        details={"fields": list(updates)},
        **client_meta(request),
    )
    db.commit()
    db.refresh(incident)
    return IncidentOut.model_validate(incident)


@router.post("/{incident_id}/timeline", response_model=TimelineOut, status_code=201)
def add_timeline_entry(
    incident_id: uuid.UUID,
    payload: TimelineCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("incidents:write")),
) -> TimelineOut:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    entry = IncidentTimeline(
        incident_id=incident.id,
        entry_type=payload.entry_type,
        content=payload.content,
        actor_id=user.id,
    )
    db.add(entry)
    record_audit(
        db,
        actor=user,
        action="incident.timeline.add",
        resource_type="incident",
        resource_id=incident.id,
        details={"entry_type": payload.entry_type},
        **client_meta(request),
    )
    db.commit()
    db.refresh(entry)
    return TimelineOut.model_validate(entry)


@router.post("/{incident_id}/report", response_model=ReportOut)
def incident_report(
    incident_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("reports:write")),
) -> ReportOut:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    rows = [
        ["Status", incident.status, "", ""],
        ["Severity", incident.severity, "", ""],
        ["Created", str(incident.created_at), "", ""],
    ]
    for entry in incident.timeline:
        rows.append(
            [
                entry.created_at.strftime("%Y-%m-%d %H:%M") if entry.created_at else "-",
                entry.entry_type,
                entry.content[:60],
                "",
            ]
        )

    path = report_path(f"incident-{incident.id}")
    generate_pdf(
        path,
        f"Incident Report: {incident.title}",
        rows,
        summary=[
            f"Incident ID: {incident.id}",
            f"Severity: {incident.severity}   Status: {incident.status}",
            f"Timeline entries: {len(incident.timeline)}",
        ],
    )
    report = Report(
        name=f"Incident report - {incident.title}",
        report_type="incident",
        parameters={"incident_id": str(incident.id)},
        file_path=str(path),
        status="ready",
        generated_by=user.id,
    )
    db.add(report)
    record_audit(
        db,
        actor=user,
        action="report.generate",
        resource_type="incident",
        resource_id=incident.id,
        details={"file": str(path)},
        **client_meta(request),
    )
    db.commit()
    db.refresh(report)
    return ReportOut.model_validate(report)


@security_events_router.get("", response_model=Page[SecurityEventOut])
def list_security_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    event_type: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("incidents:read")),
) -> Page[SecurityEventOut]:
    stmt = select(SecurityEvent)
    if event_type:
        stmt = stmt.where(SecurityEvent.event_type == event_type)
    stmt = stmt.order_by(SecurityEvent.occurred_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return Page[SecurityEventOut](
        items=[SecurityEventOut.model_validate(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if page_size else 0,
    )
