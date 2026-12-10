import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class TimelineCreate(BaseModel):
    entry_type: str = "note"
    content: str = Field(min_length=1)


class TimelineOut(ORMModel):
    id: uuid.UUID
    entry_type: str
    content: str
    actor_id: uuid.UUID | None = None
    created_at: datetime


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = None
    severity: Literal["low", "medium", "high", "critical"] = "high"
    assigned_to: uuid.UUID | None = None


class IncidentUpdate(BaseModel):
    status: Literal["open", "investigating", "contained", "closed"] | None = None
    severity: Literal["low", "medium", "high", "critical"] | None = None
    assigned_to: uuid.UUID | None = None


class IncidentOut(ORMModel):
    id: uuid.UUID
    title: str
    description: str | None = None
    severity: str
    status: str
    assigned_to: uuid.UUID | None = None
    created_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None
    timeline: list[TimelineOut] = []


class SecurityEventOut(ORMModel):
    id: uuid.UUID
    event_type: str
    source_ip: str | None = None
    destination_ip: str | None = None
    hostname: str | None = None
    username: str | None = None
    occurred_at: datetime
