import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class AlertOut(ORMModel):
    id: uuid.UUID
    indicator_id: uuid.UUID
    severity: str
    score: float
    title: str
    message: str | None = None
    status: str
    assigned_to: uuid.UUID | None = None
    created_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None


class AlertUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|acknowledged|resolved)$")
    assigned_to: uuid.UUID | None = None


class AlertRuleCreate(BaseModel):
    name: str
    description: str | None = None
    condition: dict = {}
    severity: str = "high"
    enabled: bool = True


class AlertRuleOut(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    condition: dict
    severity: str
    enabled: bool
    created_at: datetime
