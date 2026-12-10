import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.db.types import JSONType, UUIDType

indicator_tags = Table(
    "indicator_tags",
    Base.metadata,
    Column(
        "indicator_id", UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), primary_key=True
    ),
    Column("tag_id", UUIDType, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)

indicator_techniques = Table(
    "indicator_techniques",
    Base.metadata,
    Column(
        "indicator_id", UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "technique_id",
        UUIDType,
        ForeignKey("attack_techniques.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Feed(Base):
    __tablename__ = "feeds"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    feed_type = Column(String(50), nullable=False)
    url = Column(String(1024))
    api_key_env = Column(String(100))
    auth_header = Column(Boolean, default=False, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    interval_minutes = Column(Integer, default=15, nullable=False)
    last_polled_at = Column(DateTime(timezone=True))
    last_status = Column(String(50))
    last_error = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sources = relationship("IndicatorSource", back_populates="feed")


class Indicator(Base):
    __tablename__ = "indicators"
    __table_args__ = (UniqueConstraint("value", "type", name="uq_indicators_value_type"),)

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    value = Column(String(2048), nullable=False, index=True)
    type = Column(String(32), nullable=False, index=True)
    description = Column(Text)
    severity_score = Column(Float, default=0.0, nullable=False, index=True)
    confidence = Column(Float, default=0.0, nullable=False)
    country = Column(String(2), index=True)
    first_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    sources = relationship(
        "IndicatorSource", back_populates="indicator", cascade="all, delete-orphan"
    )
    enrichments = relationship(
        "Enrichment", back_populates="indicator", cascade="all, delete-orphan"
    )
    tags = relationship("Tag", secondary=indicator_tags, back_populates="indicators")
    attack_techniques = relationship(
        "AttackTechnique", secondary=indicator_techniques, back_populates="indicators"
    )
    alerts = relationship("Alert", back_populates="indicator", cascade="all, delete-orphan")


class IndicatorSource(Base):
    __tablename__ = "indicator_sources"
    __table_args__ = (
        UniqueConstraint("indicator_id", "source_name", name="uq_source_indicator_name"),
    )

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    indicator_id = Column(
        UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feed_id = Column(UUIDType, ForeignKey("feeds.id", ondelete="SET NULL"))
    source_name = Column(String(100), nullable=False)
    source_url = Column(String(1024))
    raw_data = Column(JSONType, default=dict)
    first_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    indicator = relationship("Indicator", back_populates="sources")
    feed = relationship("Feed", back_populates="sources")


class Enrichment(Base):
    __tablename__ = "enrichments"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    indicator_id = Column(
        UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider = Column(String(100), nullable=False)
    data = Column(JSONType, default=dict)
    fetched_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True))

    indicator = relationship("Indicator", back_populates="enrichments")


class IndicatorRelationship(Base):
    __tablename__ = "indicator_relationships"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    source_indicator_id = Column(
        UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_indicator_id = Column(
        UUIDType, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type = Column(String(50), nullable=False)
    confidence = Column(Float, default=0.5)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Tag(Base):
    __tablename__ = "tags"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    indicators = relationship("Indicator", secondary=indicator_tags, back_populates="tags")


class AttackTechnique(Base):
    __tablename__ = "attack_techniques"

    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    technique_id = Column(String(20), unique=True, nullable=False)  # e.g. T1566
    name = Column(String(255), nullable=False)
    tactic = Column(String(100))
    description = Column(Text)

    indicators = relationship(
        "Indicator", secondary=indicator_techniques, back_populates="attack_techniques"
    )


# Keep a JSON import referenced for tooling that introspects column types.
_ = JSON
