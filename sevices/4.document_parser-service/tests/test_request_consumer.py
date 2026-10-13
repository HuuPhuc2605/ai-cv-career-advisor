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
        declare_queue=AsyncMock(side_effect=[SimpleNamespace(),dead,queue]),
        default_exchange=SimpleNamespace(publish=AsyncMock()))
    connection=SimpleNamespace(connect=AsyncMock(),channel=AsyncMock(return_value=channel),close=AsyncMock())
    monkeypatch.setattr(consumer.aio_pika,"RobustConnection",Mock(return_value=connection))
    monkeypatch.setattr(consumer,"accept_request",Mock(side_effect=LookupError("gone")))
    await consumer.consume_parse_requests(Settings(_env_file=None,rabbitmq_url="amqp://localhost"))
    message.reject.assert_awaited_once_with(requeue=False)
    message.nack.assert_not_awaited()
    message.ack.assert_not_awaited()
    channel.default_exchange.publish.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("publish_fails", [False, True])
async def test_intake_persists_then_dispatches_before_ack(monkeypatch, publish_fails):
    order = []
    message = SimpleNamespace(body=b'{"taskId":"t","cvId":"c","fileUrl":"s3://b/k","fileType":"pdf"}',
        ack=AsyncMock(side_effect=lambda: order.append("ack")), reject=AsyncMock(), nack=AsyncMock())
    async def messages():
        yield message
    @asynccontextmanager
    async def iterator():
        yield messages()
    queue = SimpleNamespace(bind=AsyncMock(), iterator=iterator)
    channel = SimpleNamespace(set_qos=AsyncMock(), declare_exchange=AsyncMock(),
        declare_queue=AsyncMock(side_effect=[SimpleNamespace(), SimpleNamespace(name="invalid"), queue]),
        default_exchange=SimpleNamespace(publish=AsyncMock()))
    connection = SimpleNamespace(connect=AsyncMock(), channel=AsyncMock(return_value=channel), close=AsyncMock())
    monkeypatch.setattr(consumer.aio_pika, "RobustConnection", Mock(return_value=connection))
    def accept(_):
        order.append("persist")
        return "job"
    async def dispatch(_, *args):
        order.append("dispatch")
        if publish_fails:
            raise ConnectionError()
    monkeypatch.setattr(consumer, "accept_request", accept)
    monkeypatch.setattr(consumer.job_dispatcher, "dispatch_on_channel", dispatch)
    monkeypatch.setattr(consumer.asyncio, "sleep", AsyncMock())
    await consumer.consume_parse_requests(Settings(_env_file=None, rabbitmq_url="amqp://localhost"))
    assert order[:2] == ["persist", "dispatch"]
    if publish_fails:
        message.nack.assert_awaited_once_with(requeue=True)
        message.ack.assert_not_awaited()
    else:
        assert order == ["persist", "dispatch", "ack"]


@pytest.mark.asyncio
@pytest.mark.parametrize("module_name,function_name", [
    ("parse_request_consumer", "consume_parse_requests"),
    ("deletion_consumer", "consume_deletions"),
])
@pytest.mark.parametrize("failure", ["cancelled", "connection_error"])
async def test_connection_closed_when_initial_connect_fails(monkeypatch, module_name, function_name, failure):
    import asyncio
    import importlib
    module = importlib.import_module(f"app.consumers.{module_name}")
    error = asyncio.CancelledError() if failure == "cancelled" else ConnectionError()
    connection = SimpleNamespace(connect=AsyncMock(side_effect=error), close=AsyncMock())
    monkeypatch.setattr(module.aio_pika, "RobustConnection", Mock(return_value=connection))
    with pytest.raises(type(error)):
        await getattr(module, function_name)(Settings(_env_file=None, rabbitmq_url="amqp://localhost"))
    connection.close.assert_awaited_once()
    if module_name == "parse_request_consumer":
        assert module.broker_connection is None
