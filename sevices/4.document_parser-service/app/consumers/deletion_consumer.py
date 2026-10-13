import asyncio
import json
import aio_pika
from yarl import URL
from app.runtime import get_job_store
from app.runtime import build_storage


async def consume_deletions(settings) -> None:
    connection = aio_pika.RobustConnection(URL(settings.rabbitmq_url))
    try:
        await connection.connect()
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        exchange = await channel.declare_exchange("workflow-exchange", aio_pika.ExchangeType.TOPIC,
                                                   durable=True)
        queue = await channel.declare_queue("document-parser.deletions", durable=True)
        await queue.bind(exchange, routing_key="account.deletion.requested")
        async with queue.iterator() as messages:
            async for message in messages:
                try:
                    payload = json.loads(message.body)
                    user_id, request_id = payload["userId"], payload["deletionRequestId"]
                    if not isinstance(user_id, str) or not isinstance(request_id, str) or not user_id or not request_id:
                        raise ValueError()
                except (ValueError, KeyError, TypeError, UnicodeDecodeError):
                    await message.reject(requeue=False)
                    continue
                try:
                    storage = await asyncio.to_thread(build_storage)
                    await asyncio.to_thread(get_job_store().delete_account, user_id, request_id, storage)
                    ack = {"deletionRequestId": request_id, "service": "document-parser",
                           "success": True}
                    await exchange.publish(aio_pika.Message(body=json.dumps(ack).encode(),
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                        routing_key="account.deletion.acknowledged", mandatory=True)
                    await message.ack()
                except Exception:
                    await message.nack(requeue=True)
                    await asyncio.sleep(5)
    finally:
        await connection.close()
