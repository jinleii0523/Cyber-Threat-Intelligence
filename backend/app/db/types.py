"""Portable column types: native PG types in Postgres, generic ones elsewhere (SQLite tests)."""

from sqlalchemy import JSON, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

UUIDType = Uuid(as_uuid=True).with_variant(PG_UUID(as_uuid=True), "postgresql")
JSONType = JSON().with_variant(JSONB(), "postgresql")
ShortStr = String(64)
