from abc import ABC, abstractmethod
import json

import aio_pika

from app.schemas import CareerMatched, MatchFailed


class MatchResultPublisher(ABC):
    """RabbitMQ publisher for matching result events."""

    @abstractmethod
    async def publish_matched(self, event: CareerMatched) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_failed(self, event: MatchFailed) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_retry(self, event: dict[str, str], retry_count: int) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_requested(self, event: dict[str, str]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_dead_letter(self, event: dict[str, str], reason: str) -> None:
        raise NotImplementedError


class AioPikaMatchResultPublisher(MatchResultPublisher):
    def __init__(
        self,
        rabbitmq_url: str,
        exchange_name: str = "career_matching",
        retry_queue_name: str = "matcher.match.requested.retry",
        dead_letter_queue_name: str = "matcher.match.requested.dlq",
    ) -> None:
        self._rabbitmq_url = rabbitmq_url
        self._exchange_name = exchange_name
        self._retry_queue_name = retry_queue_name
        self._dead_letter_queue_name = dead_letter_queue_name
        self._connection: aio_pika.RobustConnection | None = None
        self._channel: aio_pika.abc.AbstractRobustChannel | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def _get_exchange(self) -> aio_pika.abc.AbstractExchange:
        if self._exchange is None:
            self._connection = await aio_pika.connect_robust(self._rabbitmq_url)
            self._channel = await self._connection.channel()
            self._exchange = await self._channel.declare_exchange(
                self._exchange_name,
                aio_pika.ExchangeType.DIRECT,
                durable=True,
            )
        return self._exchange

    async def publish_matched(self, event: CareerMatched) -> None:
        await self._publish("career.matched", event.model_dump(by_alias=True))

    async def publish_failed(self, event: MatchFailed) -> None:
        await self._publish("match.failed", event.model_dump(by_alias=True))

    async def publish_retry(self, event: dict[str, str], retry_count: int) -> None:
        await self._publish_to_queue(
            self._retry_queue_name, event, headers={"x-retry-count": retry_count}
        )

    async def publish_requested(self, event: dict[str, str]) -> None:
        await self._publish("match.requested", event)

    async def publish_dead_letter(self, event: dict[str, str], reason: str) -> None:
        await self._publish_to_queue(
            self._dead_letter_queue_name, event, headers={"x-failure-reason": reason}
        )

    async def _publish(
        self, routing_key: str, payload: dict, headers: dict | None = None
    ) -> None:
        exchange = await self._get_exchange()
        await exchange.publish(
            aio_pika.Message(
                body=json.dumps(payload).encode("utf-8"),
                content_type="application/json",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                headers=headers or {},
            ),
            routing_key=routing_key,
        )

    async def _publish_to_queue(
        self, queue_name: str, payload: dict, headers: dict | None = None
    ) -> None:
        await self._get_exchange()
        assert self._channel is not None
        await self._channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(payload).encode("utf-8"),
                content_type="application/json",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                headers=headers or {},
            ),
            routing_key=queue_name,
        )

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
