"""Passive queue metadata only; no purge, consume or document output."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kombu import Connection
from app.core.config import get_settings

settings = get_settings()
with Connection(settings.rabbitmq_url, connect_timeout=5) as connection:
    channel = connection.channel()
    for name in (settings.celery_task_queue, settings.rabbitmq_request_queue):
        result = channel.queue_declare(queue=name, passive=True)
        print(json.dumps({"queue": name, "ready": result.message_count,
                          "consumers": result.consumer_count}))
