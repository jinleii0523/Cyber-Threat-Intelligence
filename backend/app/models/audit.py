import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.db.types import JSONType, UUIDType


class AuditLog(Base):
    """Append-only audit trail. UPDATE/DELETE are blocked by a DB trigger."""

    __tablename__ = "audit_log"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    actor_id = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(100), nullable=False, index=True)
    resource_id = Column(String(255))
    details = Column(JSONType, default=dict)
    correlation_id = Column(String(64), index=True)
    ip_address = Column(String(64))
    user_agent = Column(Text)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    actor = relationship("User")
