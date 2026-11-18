import os

from celery import Celery

app = Celery(
    "worker",
    broker=os.getenv("CELERY_BROKER_URL", "amqp://app:app@localhost:5672//"),
    backend=os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)


@app.task
def ping() -> str:
    return "pong"
