from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "dlp_lite",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.workers.tasks_scan",
        "app.workers.tasks_reports",
    ],
)

celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_queue="default",
    task_queues={
        "scan": {"routing_key": "scan"},
        "extract": {"routing_key": "extract"},
        "detect": {"routing_key": "detect"},
        "remediate": {"routing_key": "remediate"},
        "reports": {"routing_key": "reports"},
        "dlq": {"routing_key": "dlq"},
    },
    task_routes={
        "app.workers.tasks_scan.*": {"queue": "scan"},
        "app.workers.tasks_reports.*": {"queue": "reports"},
    },
    beat_schedule={
        "dispatch-due-repos": {
            "task": "app.workers.tasks_scan.dispatch_due_repositories",
            "schedule": crontab(minute="*/15"),
        },
    },
)
