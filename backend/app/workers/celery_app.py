from celery import Celery
from kombu import Exchange, Queue

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "autonomous_job_agent",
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
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_queues=(
        Queue("default", Exchange("default"), routing_key="default"),
        Queue("crawl", Exchange("crawl"), routing_key="crawl"),
        Queue("notifications", Exchange("notifications"), routing_key="notifications"),
        Queue("dlq", Exchange("dlq"), routing_key="dlq"),
    ),
    task_default_queue="default",
    beat_schedule={
        "poll-ats-sources-every-3-min": {
            "task": "app.workers.tasks.poll_sources_by_category",
            "schedule": 180.0,
            "args": ("ats",),
        },
        "poll-rss-sources-every-10-min": {
            "task": "app.workers.tasks.poll_sources_by_category",
            "schedule": 600.0,
            "args": ("rss",),
        },
        "poll-aggregator-sources-every-15-min": {
            "task": "app.workers.tasks.poll_sources_by_category",
            "schedule": 900.0,
            "args": ("aggregator",),
        },
        "poll-search-sources-every-15-min": {
            "task": "app.workers.tasks.poll_sources_by_category",
            "schedule": 900.0,
            "args": ("search",),
        },
    },
)
