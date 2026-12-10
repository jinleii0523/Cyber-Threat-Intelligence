import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.indicators import Feed, Indicator
from app.services.ingestion import fetch_feed_records, ingest_records
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.poll_feed")
def poll_feed(feed_id: str) -> dict:
    db = SessionLocal()
    try:
        feed = db.get(Feed, uuid.UUID(feed_id))
        if feed is None or not feed.enabled:
            return {"skipped": True, "feed_id": feed_id}
        records = fetch_feed_records(feed)
        stats = ingest_records(db, feed, records)
        logger.info("polled %s: %s", feed.name, stats)
        return stats
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.poll_all_feeds")
def poll_all_feeds() -> int:
    db = SessionLocal()
    try:
        feed_ids = db.scalars(select(Feed.id).where(Feed.enabled.is_(True))).all()
    finally:
        db.close()
    for feed_id in feed_ids:
        poll_feed.delay(str(feed_id))
    return len(feed_ids)


@celery_app.task(name="app.workers.tasks.expire_indicators")
def expire_indicators() -> int:
    db = SessionLocal()
    try:
        cutoff = datetime.now(UTC) - timedelta(days=settings.DEFAULT_IOC_TTL_DAYS)
        stale = db.scalars(
            select(Indicator).where(Indicator.is_active.is_(True), Indicator.last_seen < cutoff)
        ).all()
        for indicator in stale:
            indicator.is_active = False
        db.commit()
        logger.info("expired %d indicators", len(stale))
        return len(stale)
    finally:
        db.close()
