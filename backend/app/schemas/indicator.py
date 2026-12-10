import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

IndicatorTypeLiteral = Literal["ip", "domain", "url", "hash", "email", "cve"]


class SourceOut(ORMModel):
    id: uuid.UUID
    source_name: str
    source_url: str | None = None
    first_seen: datetime
    last_seen: datetime


class TagOut(ORMModel):
    id: uuid.UUID
    name: str


class TechniqueOut(ORMModel):
    id: uuid.UUID
    technique_id: str
    name: str
    tactic: str | None = None


class IndicatorCreate(BaseModel):
    value: str = Field(min_length=1, max_length=2048)
    type: IndicatorTypeLiteral | None = None  # inferred when omitted
    description: str | None = None
    confidence: float = Field(default=50.0, ge=0, le=100)
    tags: list[str] = []
    source_name: str = "manual"


class IndicatorUpdate(BaseModel):
    description: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=100)
    is_active: bool | None = None
    severity_score: float | None = Field(default=None, ge=0, le=100)


class IndicatorOut(ORMModel):
    id: uuid.UUID
    value: str
    type: str
    description: str | None = None
    severity_score: float
    confidence: float
    country: str | None = None
    first_seen: datetime
    last_seen: datetime
    expires_at: datetime | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    sources: list[SourceOut] = []
    tags: list[TagOut] = []
    attack_techniques: list[TechniqueOut] = []


class IndicatorSummary(ORMModel):
    id: uuid.UUID
    value: str
    type: str
    severity_score: float
    confidence: float
    last_seen: datetime


class FeedOut(ORMModel):
    id: uuid.UUID
    name: str
    feed_type: str
    enabled: bool
    interval_minutes: int
    last_polled_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None


class SearchFacet(BaseModel):
    name: str
    counts: dict[str, int]


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[IndicatorSummary]
    facets: list[SearchFacet] = []
