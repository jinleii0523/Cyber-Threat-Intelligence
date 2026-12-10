import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class ReportCreate(BaseModel):
    name: str
    report_type: str = "incident"
    parameters: dict = {}


class ReportOut(ORMModel):
    id: uuid.UUID
    name: str
    report_type: str
    parameters: dict
    file_path: str | None = None
    status: str
    generated_by: uuid.UUID | None = None
    created_at: datetime
