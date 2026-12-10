import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, require_permissions
from app.db.session import get_db
from app.models.indicators import Indicator
from app.models.reports import Report
from app.models.users import User
from app.schemas.common import Page
from app.schemas.report import ReportCreate, ReportOut
from app.services.audit import record_audit
from app.services.export import generate_pdf, report_path

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=Page[ReportOut])
def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("reports:read")),
) -> Page[ReportOut]:
    stmt = select(Report).order_by(Report.created_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return Page[ReportOut](
        items=[ReportOut.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if page_size else 0,
    )


@router.post("", response_model=ReportOut, status_code=201)
def create_report(
    payload: ReportCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("reports:write")),
) -> ReportOut:
    min_score = float(payload.parameters.get("min_score", 0))
    limit = int(payload.parameters.get("limit", 100))
    indicators = db.scalars(
        select(Indicator)
        .where(Indicator.severity_score >= min_score)
        .order_by(Indicator.severity_score.desc())
        .limit(limit)
    ).all()

    rows = [
        [
            i.value,
            i.type,
            f"{i.severity_score:.1f}",
            f"{i.confidence:.0f}",
        ]
        for i in indicators
    ]
    path = report_path(payload.name)
    generate_pdf(
        path,
        payload.name,
        rows,
        summary=[
            f"Report type: {payload.report_type}",
            f"Indicators included: {len(indicators)} (min score {min_score})",
        ],
    )
    report = Report(
        name=payload.name,
        report_type=payload.report_type,
        parameters=payload.parameters,
        file_path=str(path),
        status="ready",
        generated_by=user.id,
    )
    db.add(report)
    record_audit(
        db,
        actor=user,
        action="report.generate",
        resource_type="report",
        details={"name": payload.name, "indicators": len(indicators)},
        **client_meta(request),
    )
    db.commit()
    db.refresh(report)
    return ReportOut.model_validate(report)


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("reports:read")),
) -> ReportOut:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return ReportOut.model_validate(report)


@router.get("/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("reports:read")),
):
    report = db.get(Report, report_id)
    if report is None or not report.file_path:
        raise HTTPException(status_code=404, detail="Report not found")
    try:
        return FileResponse(
            report.file_path, media_type="application/pdf", filename=f"{report.name}.pdf"
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=410, detail="Report file no longer exists") from exc
