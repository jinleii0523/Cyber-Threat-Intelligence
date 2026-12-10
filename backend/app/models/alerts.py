import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.db.types import JSONType, UUIDType


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    name = Column(String(150), unique=True, nullable=False)
    description = Column(Text)
    condition = Column(JSONType, default=dict)  # e.g. {"min_score": 80, "types": ["ip"]}
    severity = Column(String(20), default="high", nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    alerts = relationship("Alert", back_populates="rule")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    indicator_id = Column(
        UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id = Column(UUIDType, ForeignKey("alert_rules.id", ondelete="SET NULL"))
    severity = Column(String(20), nullable=False, index=True)
    score = Column(Float, default=0.0)
    title = Column(String(255), nullable=False)
    message = Column(Text)
    status = Column(String(20), default="open", nullable=False, index=True)
    assigned_to = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    acknowledged_at = Column(DateTime(timezone=True))
    resolved_at = Column(DateTime(timezone=True))

    indicator = relationship("Indicator", back_populates="alerts")
    rule = relationship("AlertRule", back_populates="alerts")
    assignee = relationship("User", foreign_keys=[assigned_to])
