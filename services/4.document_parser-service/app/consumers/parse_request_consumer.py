import asyncio
import json
import logging
import time
import aio_pika
from yarl import URL
from pydantic import ValidationError
from app.core.config import Settings
from app.schemas.events import CvParseRequested
from app.services.coordinator import accept_request
from app.services.job_dispatcher import job_dispatcher

logger = logging.getLogger(__name__)
broker_connection = None
task_channel = None


async def consume_parse_requests(settings: Settings) -> None:
    global broker_connection, task_channel
    connection = aio_pika.RobustConnection(URL(settings.rabbitmq_url))
    broker_connection = connection
    try:
        await connection.connect()
        channel = await connection.channel()
        task_channel = await connection.channel(publisher_confirms=True)
        await task_channel.declare_queue(settings.celery_task_queue, durable=True)
        await channel.set_qos(prefetch_count=10)
        exchange = await channel.declare_exchange(
            settings.rabbitmq_exchange, aio_pika.ExchangeType.DIRECT, durable=True)
        dead = await channel.declare_queue("document-parser.invalid", durable=True)
        # Keep existing request queue declaration compatible with Workflow.
        queue = await channel.declare_queue(settings.rabbitmq_request_queue, durable=True)
        await queue.bind(exchange, routing_key=settings.rabbitmq_request_routing_key)
        async with queue.iterator() as messages:
            async for message in messages:
                try:
                    if len(message.body) > 65536:
                        raise ValueError("Event too large")
                    event = CvParseRequested.model_validate(json.loads(message.body))
                    from app.core.timing import timed_step
                    with timed_step("ACCEPT", event.task_id, event.attempt):
                        job_id = await asyncio.to_thread(accept_request, event)
                    # Durable acceptance precedes dispatch; recovery handles any
                    # broker outage/crash between these steps.
                    started = time.monotonic()
                    sent = await job_dispatcher.dispatch_on_channel(job_id, task_channel, settings.celery_task_queue)
                    logger.info("taskId=%s step=DISPATCH sent=%s duration=%.3f",
                                event.task_id, sent, time.monotonic()-started)
                    await message.ack()
                except (ValidationError, ValueError, PermissionError, LookupError, UnicodeDecodeError):
                    # Preserve only the envelope/error marker, never the CV or signed URL.
                    await channel.default_exchange.publish(aio_pika.Message(
                        body=b'{"reason":"INVALID_REQUEST"}',
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT), routing_key=dead.name)
                    await message.reject(requeue=False)
                except Exception as exc:
                    logger.error("consumer failureType=%s", type(exc).__name__)
                    await message.nack(requeue=True)
                    await asyncio.sleep(2)
    finally:
        broker_connection = None
        task_channel = None
        await connection.close()


async def recover_jobs(settings: Settings) -> None:
    from app.runtime import get_job_store
    from app.publishers.parse_result_publisher import ParseResultPublisher
    from app.workers.parse_worker import process_job
    store = get_job_store()
    publisher = ParseResultPublisher(settings.rabbitmq_url, settings.rabbitmq_exchange)
    while True:
        try:
            from app.runtime import build_storage
            storage = await asyncio.to_thread(build_storage)
            if settings.upload_cache_directory:
                await asyncio.to_thread(storage.cache.sweep)
            await asyncio.to_thread(store.check_schema)
            for job_id in await asyncio.to_thread(store.recoverable):
                if task_channel is not None and not task_channel.is_closed:
                    await job_dispatcher.dispatch_on_channel(job_id, task_channel, settings.celery_task_queue)
            await asyncio.to_thread(store.relay, publisher)
        except Exception as exc:
            logger.error("recovery failureType=%s", type(exc).__name__)
        await asyncio.sleep(settings.recovery_interval_seconds)
