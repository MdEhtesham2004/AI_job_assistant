"""Celery application (Phase 1 §2.7). Task state lives in PostgreSQL, so no result backend.

Run a worker (Windows needs the solo pool):
    uv run celery -A app.workers.celery_app worker --pool=solo -Q default,ai,pdf,email -l info
Run the scheduler (saved searches, scheduled emails; exactly one beat process):
    uv run celery -A app.workers.celery_app beat -l info
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings
from app.core.monitoring import init_sentry

settings = get_settings()
init_sentry(settings, component="worker")  # no-op without SENTRY_DSN

celery_app = Celery("ai_job_platform", broker=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_default_queue="default",
    task_acks_late=True,  # a crashed worker leaves the message for another one
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    beat_schedule={
        # Phase 8: start saved searches whose cron time has passed (in the user's time zone).
        "saved-searches-due": {
            "task": "tasks.dispatch_saved_searches",
            "schedule": 300.0,
            "options": {"queue": "default", "expires": 290},
        },
        # Phase 12: approved emails whose send time has come (cap + gap respected).
        "outbox-due": {
            "task": "tasks.dispatch_outbox",
            "schedule": 60.0,
            "options": {"queue": "email", "expires": 55},
        },
        # Phase 13: replies / bounces / follow-ups / no-response.
        "replies-poll": {
            "task": "tasks.poll_replies",
            "schedule": 300.0,
            "options": {"queue": "default", "expires": 290},
        },
        # Phase 17: prep packs for applications that reached Interview (e.g. by a reply).
        "interview-preps-due": {
            "task": "tasks.dispatch_preps",
            "schedule": 300.0,
            "options": {"queue": "default", "expires": 290},
        },
        # Phase 16: daily best-matches digest once the user's local hour has come.
        "digests-due": {
            "task": "tasks.dispatch_digests",
            "schedule": 900.0,
            "options": {"queue": "default", "expires": 880},
        },
        # Phase 20: the daily apply pipeline (prepare applications) at the user's hour.
        "automations-due": {
            "task": "tasks.dispatch_automations",
            "schedule": 900.0,
            "options": {"queue": "default", "expires": 880},
        },
        # Tasks whose message or worker was lost: fail them so nothing waits on them.
        "stuck-tasks": {
            "task": "tasks.fail_stuck_tasks",
            "schedule": 300.0,
            "options": {"queue": "default", "expires": 290},
        },
        # Phase 27: company job boards at 01:30 IST, before the expiry below.
        "job-boards": {
            "task": "tasks.refresh_job_boards",
            "schedule": crontab(hour=20, minute=0),
            "options": {"queue": "default", "expires": 3600},
        },
        # JSearch jobs no search returned for 30 days: mark expired (kept, not deleted).
        # A clock time, not every 24 h: Beat's schedule file is lost on each deploy, which
        # would restart a 24 h countdown every time.
        "expire-old-jobs": {
            "task": "tasks.expire_old_jobs",
            "schedule": crontab(hour=20, minute=30),
            "options": {"queue": "default", "expires": 3600},
        },
    },
)
