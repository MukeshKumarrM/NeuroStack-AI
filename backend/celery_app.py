"""
Celery application configuration for NeuroStack AI.
Handles background tasks: model training, dataset processing, report generation.
"""
import os
from celery import Celery

# Read Redis URL from environment (set in docker-compose / .env)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

celery_app = Celery(
    "neurostack",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "tasks.training",
        "tasks.processing",
    ],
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
    result_expires=86400,  # 24 hours
    task_routes={
        "tasks.training.*": {"queue": "training"},
        "tasks.processing.*": {"queue": "processing"},
    },
)

# Alias so `celery -A celery_app worker` works
app = celery_app

if __name__ == "__main__":
    celery_app.start()
