"""Correlate external indicators with internal security telemetry."""

import logging

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.alerts import Alert
from app.models.incidents import SecurityEvent
from app.models.indicators import Indicator
from app.services.scoring import severity_label

logger = logging.getLogger(__name__)


def _ensure_alert(
    db: Session,
    indicator: Indicator,
    *,
    title: str,
    message: str,
    severity: str,
) -> Alert | None:
    existing = db.scalar(
        select(Alert).where(
            Alert.indicator_id == indicator.id,
            Alert.title == title,
            Alert.status.in_(["open", "acknowledged"]),
        )
    )
    if existing is not None:
        return None
    alert = Alert(
        indicator_id=indicator.id,
        severity=severity,
        score=indicator.severity_score,
        title=title,
        message=message,
        status="open",
    )
    db.add(alert)
    db.flush()  # sessions use autoflush=False; make the alert visible to the next query
    return alert


def correlate(db: Session, indicator: Indicator) -> list[Alert]:
    """Create alerts for internal sightings or high severity. Returns new alerts."""
    created: list[Alert] = []
    events = db.scalars(
        select(SecurityEvent)
        .where(
            or_(
                SecurityEvent.source_ip == indicator.value,
                SecurityEvent.destination_ip == indicator.value,
                SecurityEvent.hostname == indicator.value,
            )
        )
        .limit(25)
    ).all()

    if events:
        alert = _ensure_alert(
            db,
            indicator,
            title=f"Internal sightings of {indicator.value}",
            message=(
                f"{len(events)} security event(s) reference this indicator "
                f"(event types: {', '.join(sorted({e.event_type for e in events}))})."
            ),
            severity=severity_label(indicator.severity_score),
        )
        if alert:
            created.append(alert)

    if indicator.severity_score >= settings.SEVERITY_ALERT_THRESHOLD:
        alert = _ensure_alert(
            db,
            indicator,
            title=f"High-severity indicator: {indicator.value}",
            message=(
                f"Score {indicator.severity_score} ≥ threshold {settings.SEVERITY_ALERT_THRESHOLD}."
            ),
            severity=severity_label(indicator.severity_score),
        )
        if alert:
            created.append(alert)

    return created


def alert_payload(alert: Alert, indicator: Indicator) -> dict:
    return {
        "event": "alert.created",
        "alert_id": str(alert.id),
        "indicator_id": str(indicator.id),
        "value": indicator.value,
        "type": indicator.type,
        "severity": alert.severity,
        "score": alert.score,
        "title": alert.title,
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
    }
