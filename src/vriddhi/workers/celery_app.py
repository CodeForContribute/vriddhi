"""
Celery Application Configuration.

Configures Celery for background task processing with:
- Redis as message broker
- Result backend
- Task routing
- Scheduled tasks (Celery Beat)
"""

from celery import Celery
from celery.schedules import crontab
from kombu import Exchange, Queue

from vriddhi.config import get_settings

settings = get_settings()

# Create Celery app
celery_app = Celery(
    "vriddhi",
    broker=settings.redis.url,
    backend=settings.redis.url,
    include=[
        "vriddhi.workers.optimization",
        "vriddhi.workers.data_sync",
        "vriddhi.workers.push_notifications",
    ],
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    # Result backend settings
    result_expires=3600 * 24,  # 24 hours
    result_extended=True,
    # Task execution settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=600,  # 10 minutes hard limit
    task_soft_time_limit=540,  # 9 minutes soft limit
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    worker_max_tasks_per_child=100,
    # Rate limiting
    task_default_rate_limit="100/m",
    # Retry settings
    task_default_retry_delay=60,
    task_max_retries=3,
    # Task routing
    task_routes={
        "vriddhi.workers.optimization.*": {"queue": "optimization"},
        "vriddhi.workers.data_sync.*": {"queue": "data_sync"},
        "vriddhi.workers.push_notifications.*": {"queue": "notifications"},
    },
    # Queue definitions
    task_queues=(
        Queue("default", Exchange("default"), routing_key="default"),
        Queue("optimization", Exchange("optimization"), routing_key="optimization"),
        Queue("data_sync", Exchange("data_sync"), routing_key="data_sync"),
        Queue("notifications", Exchange("notifications"), routing_key="notifications"),
    ),
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
)

# Celery Beat schedule (periodic tasks)
celery_app.conf.beat_schedule = {
    # Sync prices every 5 minutes during market hours (9:15 AM - 3:30 PM IST)
    "sync-prices-market-hours": {
        "task": "vriddhi.workers.data_sync.sync_prices",
        "schedule": crontab(minute="*/5", hour="9-15", day_of_week="1-5"),
        "options": {"queue": "data_sync"},
    },
    # Sync end-of-day prices at 4 PM IST
    "sync-prices-eod": {
        "task": "vriddhi.workers.data_sync.sync_prices_eod",
        "schedule": crontab(minute="0", hour="16", day_of_week="1-5"),
        "options": {"queue": "data_sync"},
    },
    # Sync mutual fund NAVs at 10 PM IST (after NAV publication)
    "sync-nav-daily": {
        "task": "vriddhi.workers.data_sync.sync_nav",
        "schedule": crontab(minute="0", hour="22", day_of_week="1-5"),
        "options": {"queue": "data_sync"},
    },
    # Pull holdings from connected brokers at 4:30 PM IST, after the close and
    # after EOD prices. Zerodha tokens expire at 6 AM, so this only picks up
    # users who signed in that day; the rest are asked to reconnect.
    "sync-broker-holdings-daily": {
        "task": "vriddhi.workers.data_sync.sync_broker_holdings",
        "schedule": crontab(minute="30", hour="16", day_of_week="1-5"),
        "options": {"queue": "data_sync"},
    },
    # Sync FII/DII data at 6 PM IST
    "sync-fii-dii-daily": {
        "task": "vriddhi.workers.data_sync.sync_fii_dii",
        "schedule": crontab(minute="0", hour="18", day_of_week="1-5"),
        "options": {"queue": "data_sync"},
    },
    # Refresh regime detection daily at 5 PM IST
    "refresh-regime": {
        "task": "vriddhi.workers.optimization.refresh_regime_detection",
        "schedule": crontab(minute="0", hour="17", day_of_week="1-5"),
        "options": {"queue": "optimization"},
    },
    # Cleanup old job results weekly
    "cleanup-old-results": {
        "task": "vriddhi.workers.data_sync.cleanup_old_results",
        "schedule": crontab(minute="0", hour="2", day_of_week="0"),
        "options": {"queue": "default"},
    },
}


# Task event handlers
@celery_app.task(bind=True)
def debug_task(self):
    """Debug task for testing."""
    print(f"Request: {self.request!r}")
    return {"status": "ok"}


# Custom task base class with logging
import structlog
from celery import Task

logger = structlog.get_logger(__name__)


class LoggedTask(Task):
    """Base task with structured logging."""

    abstract = True

    def on_success(self, retval, task_id, args, kwargs):
        """Log successful task completion."""
        logger.info(
            "task_success",
            task_id=task_id,
            task_name=self.name,
        )

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Log task failure."""
        logger.error(
            "task_failure",
            task_id=task_id,
            task_name=self.name,
            error=str(exc),
            traceback=str(einfo),
        )

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Log task retry."""
        logger.warning(
            "task_retry",
            task_id=task_id,
            task_name=self.name,
            error=str(exc),
            retry_count=self.request.retries,
        )


# Register base class
celery_app.Task = LoggedTask


# Health check task
@celery_app.task(name="health_check")
def health_check():
    """Health check task for monitoring."""
    redis_url = settings.redis.url
    return {
        "status": "healthy",
        "broker": redis_url.split("@")[-1] if "@" in redis_url else redis_url,
    }


def get_celery_app():
    """Get the configured Celery app instance."""
    return celery_app
