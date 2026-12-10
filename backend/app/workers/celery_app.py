from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "threatlens",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    worker_hijack_root_logger=False,
)

celery_app.conf.beat_schedule = {
    "poll-feeds-every-15-minutes": {
        "task": "app.workers.tasks.poll_all_feeds",
        "schedule": 15 * 60.0,
    },
    "expire-indicators-daily": {
        "task": "app.workers.tasks.expire_indicators",
        "schedule": crontab(hour=3, minute=0),
    },
}

# `celery -A app.workers.celery_app ...` resolves `app` inside this module.
app = celery_app
