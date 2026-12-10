from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.indicators import Feed, Indicator, IndicatorSource


def find_indicator(db: Session, value: str, itype: str) -> Indicator | None:
    return db.scalar(select(Indicator).where(Indicator.value == value, Indicator.type == itype))


def find_or_create_indicator(
    db: Session,
    *,
    value: str,
    itype: str,
    source_name: str,
    source_url: str | None = None,
    feed: Feed | None = None,
    raw_data: dict | None = None,
    description: str | None = None,
    confidence: float | None = None,
) -> tuple[Indicator, bool]:
    """Deduplicate by (value, type), merging provenance. Returns (indicator, created)."""
    now = datetime.now(UTC)
    indicator = find_indicator(db, value, itype)
    created = False
    if indicator is None:
        indicator = Indicator(
            value=value,
            type=itype,
            description=description,
            confidence=confidence or 50.0,
            first_seen=now,
            last_seen=now,
        )
        db.add(indicator)
        db.flush()  # assign id for the source FK
        created = True
    else:
        indicator.last_seen = now
        if description and not indicator.description:
            indicator.description = description
        if confidence is not None:
            indicator.confidence = max(indicator.confidence or 0.0, confidence)

    existing_source = db.scalar(
        select(IndicatorSource).where(
            IndicatorSource.indicator_id == indicator.id,
            IndicatorSource.source_name == source_name,
        )
    )
    if existing_source is None:
        db.add(
            IndicatorSource(
                indicator_id=indicator.id,
                feed_id=feed.id if feed else None,
                source_name=source_name,
                source_url=source_url,
                raw_data=raw_data or {},
                first_seen=now,
                last_seen=now,
            )
        )
    else:
        existing_source.last_seen = now

    db.flush()
    return indicator, created


def merge_count(db: Session) -> int:
    """Number of indicators that have more than one source (dedupe evidence)."""
    from sqlalchemy import func

    rows = db.execute(
        select(IndicatorSource.indicator_id, func.count())
        .group_by(IndicatorSource.indicator_id)
        .having(func.count() > 1)
    ).all()
    return len(rows)
