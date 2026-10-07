import asyncio
import json
import logging
import aio_pika
from pydantic import ValidationError
from app.core.config import Settings
from app.schemas.events import CvParseRequested
from app.services.coordinator import accept_request

logger = logging.getLogger(__name__)
broker_connection = None


async def consume_parse_requests(settings: Settings) -> None:
    global broker_connection
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    broker_connection = connection
    try:
        channel = await connection.channel()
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
                    await asyncio.to_thread(accept_request, event)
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
        await connection.close()


async def recover_jobs(settings: Settings) -> None:
    from app.runtime import get_job_store
    from app.publishers.parse_result_publisher import ParseResultPublisher
    from app.workers.parse_worker import process_job
    store = get_job_store()
    publisher = ParseResultPublisher(settings.rabbitmq_url, settings.rabbitmq_exchange)
    while True:
        try:
            await asyncio.to_thread(store.check_schema)
            for job_id in await asyncio.to_thread(store.recoverable):
                await asyncio.to_thread(process_job.delay, job_id)
            await asyncio.to_thread(store.relay, publisher)
        except Exception as exc:
            logger.error("recovery failureType=%s", type(exc).__name__)
        await asyncio.sleep(settings.recovery_interval_seconds)
