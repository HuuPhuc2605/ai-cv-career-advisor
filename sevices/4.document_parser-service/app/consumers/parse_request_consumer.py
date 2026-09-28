import json
import logging

import aio_pika

from app.core.config import Settings
from app.schemas.events import CvParseRequested
from app.workers.parse_worker import process_cv

logger = logging.getLogger(__name__)


async def consume_parse_requests(settings: Settings) -> None:
    if not settings.rabbitmq_url:
        raise RuntimeError("RABBITMQ_URL is required to start the consumer")
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    channel = await connection.channel()
    exchange = await channel.declare_exchange(
        settings.rabbitmq_exchange, aio_pika.ExchangeType.DIRECT, durable=True
    )
    queue = await channel.declare_queue(settings.rabbitmq_request_queue, durable=True)
    await queue.bind(exchange, routing_key=settings.rabbitmq_request_routing_key)

    try:
        async with queue.iterator() as messages:
            async for message in messages:
                async with message.process(requeue=True):
                    event = CvParseRequested.model_validate(json.loads(message.body))
                    process_cv.delay(
                        event.task_id, event.cv_id, event.file_url, event.file_type
                    )
                    logger.info(
                        "taskId=%s cvId=%s step=CONSUME status=DISPATCHED",
                        event.task_id,
                        event.cv_id,
                    )
    finally:
        await connection.close()
