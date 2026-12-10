import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, require_permissions
from app.db.session import get_db
from app.models.indicators import Feed
from app.models.users import User
from app.schemas.indicator import FeedOut
from app.services.audit import record_audit
from app.services.ingestion import fetch_feed_records, ingest_records

router = APIRouter(prefix="/feeds", tags=["feeds"])


@router.get("", response_model=list[FeedOut])
def list_feeds(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("feeds:read")),
) -> list[FeedOut]:
    feeds = db.scalars(select(Feed).order_by(Feed.name)).all()
    return [FeedOut.model_validate(f) for f in feeds]


@router.get("/{feed_id}", response_model=FeedOut)
def get_feed(
    feed_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions("feeds:read")),
) -> FeedOut:
    feed = db.get(Feed, feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail="Feed not found")
    return FeedOut.model_validate(feed)


@router.post("/{feed_id}/poll")
def poll_feed(
    feed_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("feeds:write")),
) -> dict:
    """Fetch + ingest one feed synchronously (also runs every 15 min via Celery beat)."""
    feed = db.get(Feed, feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail="Feed not found")
    records = fetch_feed_records(feed)
    stats = ingest_records(db, feed, records)
    record_audit(
        db,
        actor=user,
        action="feed.poll",
        resource_type="feed",
        resource_id=feed.id,
        details={"feed": feed.name, **stats},
        **client_meta(request),
    )
    db.commit()
    return {"feed": feed.name, **stats}


@router.patch("/{feed_id}/toggle", response_model=FeedOut)
def toggle_feed(
    feed_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permissions("feeds:write")),
) -> FeedOut:
    feed = db.get(Feed, feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail="Feed not found")
    feed.enabled = not feed.enabled
    record_audit(
        db,
        actor=user,
        action="feed.toggle",
        resource_type="feed",
        resource_id=feed.id,
        details={"enabled": feed.enabled},
        **client_meta(request),
    )
    db.commit()
    db.refresh(feed)
    return FeedOut.model_validate(feed)
