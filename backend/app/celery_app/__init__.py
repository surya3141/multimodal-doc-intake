"""
Celery application configuration for async document processing.
"""

from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "multimodal_doc_intake",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.celery_app.tasks.process_document": {"queue": "processing"},
        "app.celery_app.tasks.batch_process": {"queue": "batch"},
    },
)

celery_app.autodiscover_tasks(["app.celery_app"])
