import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.users import User


def record_audit(
    db: Session,
    *,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: str | uuid.UUID | None = None,
    details: dict | None = None,
    correlation_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    """Add an append-only audit row. The caller owns the transaction commit."""
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    return entry
