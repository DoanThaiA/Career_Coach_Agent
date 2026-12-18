from celery import Celery

from src.core.config import settings
from src.core.logger import configure_logging

configure_logging()

celery_app = Celery(
    "document_worker",
    broker=settings.RABBITMQ_URL,
    backend=settings.REDIS_URL,
    include=["worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Ho_Chi_Minh",
    enable_utc=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,
    task_soft_time_limit=settings.TASK_SOFT_TIME_LIMIT,
    task_time_limit=settings.TASK_TIME_LIMIT,
    result_extended=True,
    result_expires=settings.TASK_RESULT_EXPIRES,
    broker_connection_retry_on_startup=True,
)
