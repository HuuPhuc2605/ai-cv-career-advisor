"""Bounded inference, durable recovery and confirmed outbox."""
import asyncio
import json
import logging
import time
from contextlib import suppress
from datetime import datetime, timezone
import aio_pika
from pamqp.commands import Basic
from app.services.job_processor import MatchCommand

logger = logging.getLogger(__name__)


class MatcherRuntime:
    def __init__(self, settings, store, processor, encoder):
        self.settings, self.store, self.processor, self.encoder = settings, store, processor, encoder
        self.connection = self.channel = self.exchange = self.queue = None
        self.tasks = []
        self.job_tasks = set()
        self.last_database_ok = 0.

    async def start(self):
        await asyncio.to_thread(self.encoder.warmup)
        health = await asyncio.to_thread(self.store.rpc, "matcher_jd_health")
        if health.get("contractVersion") != 2:
            raise RuntimeError("Matcher migration contractVersion 2 required")
        self.last_database_ok = time.monotonic()
        try:
            self.connection = await aio_pika.connect_robust(self.settings.rabbitmq_url, timeout=20)
            self.channel = await self.connection.channel(publisher_confirms=True, on_return_raises=True)
            await self.channel.set_qos(
                prefetch_count=self.settings.matcher_inference_concurrency
            )
            self.exchange = await self.channel.declare_exchange(self.settings.matcher_exchange,
                aio_pika.ExchangeType.DIRECT, durable=True)
            dead = await self.channel.declare_queue("matcher.v2.invalid", durable=True)
            self.queue = await self.channel.declare_queue("matcher.v2.requested", durable=True,
                arguments={"x-dead-letter-exchange": "", "x-dead-letter-routing-key": dead.name})
            for key in ("matching.jd.requested", "matching.reference.requested"):
                await self.queue.bind(self.exchange, routing_key=key)
            self.tasks = [asyncio.create_task(self.consume()),
                          asyncio.create_task(self.recover()), asyncio.create_task(self.relay())]
        except BaseException:
            await self.stop()
            raise

    async def consume(self):
        async with self.queue.iterator() as messages:
            async for message in messages:
                while len(self.job_tasks) >= self.settings.matcher_inference_concurrency:
                    done, pending = await asyncio.wait(
                        self.job_tasks,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    self.job_tasks = set(pending)
                    await asyncio.gather(*done)
                task = asyncio.create_task(self._consume_one(message))
                self.job_tasks.add(task)
            if self.job_tasks:
                await asyncio.gather(*self.job_tasks)

    async def _consume_one(self, message):
        try:
            if len(message.body) > 65536:
                raise ValueError("Command too large")
            payload = json.loads(message.body)
            MatchCommand.model_validate(payload)
        except (ValueError, TypeError):
            await message.reject(requeue=False)
            return
        try:
            await asyncio.to_thread(self.processor.process, payload)
            await message.ack()
        except Exception as error:
            logger.warning("Matching deferred errorType=%s", type(error).__name__)
            await asyncio.sleep(2)
            await message.nack(requeue=True)

    async def recover(self):
        while True:
            try:
                await asyncio.to_thread(self.store.rpc, "matcher_cleanup")
                pending = await asyncio.to_thread(self.store.rpc, "matcher_jd_pending")
                self.last_database_ok = time.monotonic()
                for payload in pending:
                    try:
                        await asyncio.to_thread(self.processor.process, payload)
                    except Exception as error:
                        logger.warning("Job recovery deferred errorType=%s", type(error).__name__)
            except Exception as error:
                self.last_database_ok = 0.
                logger.warning("Recovery unavailable errorType=%s", type(error).__name__)
            await asyncio.sleep(self.settings.recovery_interval_seconds)

    async def relay_once(self):
        rows = await asyncio.to_thread(self.store.rows, "matcher_jd_outbox",
                                      published_at="is.null", order="id", limit="50")
        for row in rows:
            payload = dict(row["payload"], eventId=f"matcher:{row['id']}")
            confirmed = await self.exchange.publish(aio_pika.Message(json.dumps(payload).encode(),
                content_type="application/json", message_id=payload["eventId"],
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                routing_key=row["routing_key"], mandatory=True, timeout=10)
            if not isinstance(confirmed, Basic.Ack):
                raise RuntimeError("Publish not acknowledged")
            await asyncio.to_thread(self.store.request, "PATCH", "matcher_jd_outbox",
                {"published_at": datetime.now(timezone.utc).isoformat()}, {"id": "eq." + str(row["id"])})

    async def relay(self):
        while True:
            try:
                await self.relay_once()
            except Exception as error:
                logger.warning("Outbox deferred errorType=%s", type(error).__name__)
            await asyncio.sleep(self.settings.recovery_interval_seconds)

    def is_ready(self) -> bool:
        return bool(self.connection and not self.connection.is_closed
                    and self.connection.connected.is_set()
                    and self.channel and not self.channel.is_closed
                    and len(self.tasks) == 3 and all(not t.done() for t in self.tasks)
                    and time.monotonic() - self.last_database_ok < 30)

    async def stop(self):
        for task in self.tasks:
            task.cancel()
        for task in self.job_tasks:
            task.cancel()
        for task in self.tasks:
            with suppress(asyncio.CancelledError, Exception):
                await task
        if self.job_tasks:
            await asyncio.gather(*self.job_tasks, return_exceptions=True)
            self.job_tasks.clear()
        if self.connection:
            await self.connection.close()
        # Cancellation cannot stop a running inference thread. Drain its claim/finish
        # before the API lifespan closes the shared HTTP client.
        if self.processor is not None:
            await asyncio.to_thread(self._drain_processor)

    def _drain_processor(self):
        with self.processor.lock:
            pass
