"""Bound duplicate dispatch in one API process; DB claim remains authoritative."""
import threading
import time
import json
from collections.abc import Callable


class JobDispatcher:
    def __init__(self, interval: float = 60, clock: Callable[[], float] = time.monotonic):
        self.interval = interval
        self.clock = clock
        self.pending: dict[str, float] = {}
        self.lock = threading.Lock()

    def dispatch(self, job_id: str) -> bool:
        from app.workers.parse_worker import process_job
        now = self.clock()
        with self.lock:
            self.pending = {key: due for key, due in self.pending.items() if due > now}
            if job_id in self.pending:
                return False
            # Hold the lock until broker acceptance so concurrent intake/recovery
            # cannot publish twice. Failure leaves no suppression record.
            process_job.apply_async(args=[job_id], task_id=job_id)
            self.pending[job_id] = now + self.interval
            return True

    async def dispatch_on_channel(self, job_id: str, channel, queue: str) -> bool:
        """Reuse the consumer's confirmed AMQP connection for Celery protocol v2."""
        import aio_pika
        from app.workers.parse_worker import celery_app
        now = self.clock()
        with self.lock:
            self.pending = {key: due for key, due in self.pending.items() if due > now}
            if job_id in self.pending:
                return False
            self.pending[job_id] = now + self.interval
        try:
            task = celery_app.amqp.create_task_message(
                job_id, "document_parser.process_job", args=[job_id], kwargs={})
            await channel.default_exchange.publish(aio_pika.Message(
                body=json.dumps(task.body).encode(), headers=task.headers,
                content_type="application/json", content_encoding="utf-8",
                correlation_id=job_id, delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                routing_key=queue, mandatory=True)
        except BaseException:
            with self.lock:
                if self.pending.get(job_id) == now + self.interval:
                    self.pending.pop(job_id, None)
            raise
        return True


job_dispatcher = JobDispatcher()
