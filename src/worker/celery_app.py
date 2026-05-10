import os
from celery import Celery
from celery.schedules import crontab

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
BEAT_INTERVAL = int(os.getenv("CELERY_BEAT_INTERVAL", "60"))

app = Celery("dq_worker", broker=REDIS_URL, include=["tasks.pipeline"])

app.conf.beat_schedule = {
    "run-dq-pipeline": {
        "task": "worker.tasks.pipeline.run_dq_pipeline",
        "schedule": BEAT_INTERVAL,
    }
}
app.conf.timezone = "UTC"
app.conf.task_serializer = "json"
app.conf.result_serializer = "json"
app.conf.accept_content = ["json"]
