import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.db.types import JSONType, UUIDType


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    severity = Column(String(20), default="high", nullable=False, index=True)
    status = Column(String(30), default="open", nullable=False, index=True)
    assigned_to = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"))
    created_by = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    closed_at = Column(DateTime(timezone=True))

    timeline = relationship(
        "IncidentTimeline",
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="IncidentTimeline.created_at",
    )
    assignee = relationship("User", foreign_keys=[assigned_to])
    creator = relationship("User", foreign_keys=[created_by])


class IncidentTimeline(Base):
    __tablename__ = "incident_timeline"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    incident_id = Column(
        UUIDType, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_type = Column(String(50), default="note", nullable=False)
    content = Column(Text, nullable=False)
    actor_id = Column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    incident = relationship("Incident", back_populates="timeline")
    actor = relationship("User")


class SecurityEvent(Base):
    __tablename__ = "security_events"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    event_type = Column(String(100), nullable=False, index=True)
    source_ip = Column(String(64), index=True)
    destination_ip = Column(String(64), index=True)
    hostname = Column(String(255), index=True)
    username = Column(String(255))
    raw_data = Column(JSONType, default=dict)
    occurred_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
