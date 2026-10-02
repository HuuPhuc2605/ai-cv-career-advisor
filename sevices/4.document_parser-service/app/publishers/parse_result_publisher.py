import json

from kombu import Connection, Exchange, Producer

from app.schemas.events import CvParseFailed, CvParsed


class ParseResultPublisher:
    def __init__(self, broker_url: str, exchange_name: str) -> None:
        self.broker_url = broker_url
        self.exchange = Exchange(exchange_name, type="direct", durable=True)

    def publish_parsed(self, event: CvParsed) -> None:
        self._publish("cv.parsed", event.model_dump(by_alias=True))

    def publish_failed(self, event: CvParseFailed) -> None:
        self._publish("cv.parse.failed", event.model_dump(by_alias=True))

    def _publish(self, routing_key: str, payload: dict[str, object]) -> None:
        with Connection(self.broker_url) as connection:
            producer = Producer(connection)
            producer.publish(
                json.dumps(payload),
                exchange=self.exchange,
                routing_key=routing_key,
                serializer="raw",
                content_type="application/json",
                delivery_mode=2,
                declare=[self.exchange],
            )
