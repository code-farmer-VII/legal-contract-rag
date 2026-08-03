from app.config import get_settings

settings = get_settings()

try:
    from celery import Celery
except ImportError:  # pragma: no cover
    Celery = None

if Celery is not None:
    celery_app = Celery(
        "enterprise_rag",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
        include=["app.workers.tasks"],
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=3600,
        worker_prefetch_multiplier=1,
    )
else:
    celery_app = None
