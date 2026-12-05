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
        self.publish(routing_key, payload)

    def publish(self, routing_key: str, payload: dict[str, object]) -> None:
        returned = []
        def on_return(*args):
            returned.append(True)
        with Connection(self.broker_url, connect_timeout=5,
                        transport_options={"confirm_publish": True}) as connection:
            producer = Producer(connection, on_return=on_return)
            producer.publish(
                json.dumps(payload),
                exchange=self.exchange,
                routing_key=routing_key,
                serializer="raw",
                content_type="application/json",
                delivery_mode=2,
                declare=[self.exchange],
                mandatory=True,
                timeout=10,
            )
            if returned:
                raise ConnectionError("Result has no bound queue")
