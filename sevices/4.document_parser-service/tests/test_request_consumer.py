from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from app.core.config import Settings
from app.consumers import parse_request_consumer as consumer


@pytest.mark.asyncio
async def test_missing_document_is_quarantined_instead_of_requeued_forever(monkeypatch):
    message=SimpleNamespace(body=b'{"taskId":"t","cvId":"gone","fileUrl":"s3://b/k","fileType":"pdf"}',
                            ack=AsyncMock(),reject=AsyncMock(),nack=AsyncMock())
    async def messages():
        yield message
    @asynccontextmanager
    async def iterator():
        yield messages()
    queue=SimpleNamespace(bind=AsyncMock(),iterator=iterator)
    dead=SimpleNamespace(name="document-parser.invalid")
    channel=SimpleNamespace(set_qos=AsyncMock(),declare_exchange=AsyncMock(),
        declare_queue=AsyncMock(side_effect=[dead,queue]),
        default_exchange=SimpleNamespace(publish=AsyncMock()))
    connection=SimpleNamespace(channel=AsyncMock(return_value=channel),close=AsyncMock())
    monkeypatch.setattr(consumer.aio_pika,"connect_robust",AsyncMock(return_value=connection))
    monkeypatch.setattr(consumer,"accept_request",Mock(side_effect=LookupError("gone")))
    await consumer.consume_parse_requests(Settings(_env_file=None,rabbitmq_url="amqp://localhost"))
    message.reject.assert_awaited_once_with(requeue=False)
    message.nack.assert_not_awaited()
    message.ack.assert_not_awaited()
    channel.default_exchange.publish.assert_awaited_once()
