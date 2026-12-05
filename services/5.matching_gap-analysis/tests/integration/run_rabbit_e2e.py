import asyncio
import contextlib
import json
import selectors
import sys
import uuid
from pathlib import Path

import aio_pika
from sqlalchemy import text

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

from app.consumers.match_request_consumer import (  # noqa: E402
    AioPikaMatchRequestConsumer,
    MatchingRequestProcessor,
)
from app.core.config import Settings  # noqa: E402
from app.core.database import create_database  # noqa: E402
from app.publishers.match_result_publisher import AioPikaMatchResultPublisher  # noqa: E402
from app.repositories.career_repository import SqlAlchemyCareerRepository  # noqa: E402
from app.repositories.recommendation_repository import (  # noqa: E402
    SqlAlchemyRecommendationRepository,
)
from app.repositories.user_skill_repository import SqlAlchemyUserSkillRepository  # noqa: E402
from app.services.bert_semantic_matcher import LocalBertSemanticMatcher  # noqa: E402
from app.services.candidate_profile_builder import SqlAlchemyCandidateProfileBuilder  # noqa: E402
from app.services.gap_analysis import RuleBasedGapAnalysis  # noqa: E402
from app.services.job_requirement_builder import SqlAlchemyJobRequirementBuilder  # noqa: E402
from app.services.matching_engine import RuleBasedMatchingEngine  # noqa: E402
from app.services.skill_normalizer import DefaultSkillNormalizer  # noqa: E402


TEST_DATABASE_URL = "postgresql+psycopg://matcher_test:matcher_test@localhost:5432/matcher_gap_test"
RABBITMQ_URL = "amqp://guest:guest@localhost:5672/"
EXCHANGE = "career_matching"
MAIN_QUEUE = "matcher.match.requested"
RETRY_QUEUE = "matcher.match.requested.retry"
DLQ = "matcher.match.requested.dlq"
settings = Settings(
    _env_file=SERVICE_ROOT / "tests" / "integration" / ".env.integration",
    database_url=TEST_DATABASE_URL,
    rabbitmq_url=RABBITMQ_URL,
)


async def db_counts() -> dict[str, int]:
    engine, _ = create_database(TEST_DATABASE_URL)
    try:
        async with engine.connect() as connection:
            return {
                table: (
                    await connection.execute(text(f"SELECT COUNT(*) FROM {table}"))
                ).scalar_one()
                for table in ("user_skills", "career_recommendations", "skill_gaps")
            }
    finally:
        await engine.dispose()


def processor_factory():
    normalizer = DefaultSkillNormalizer()
    matcher = LocalBertSemanticMatcher(settings)

    def create() -> MatchingRequestProcessor:
        _, session_factory = create_database(TEST_DATABASE_URL)
        session = session_factory()
        return MatchingRequestProcessor(
            candidate_builder=SqlAlchemyCandidateProfileBuilder(
                session, normalizer, SqlAlchemyUserSkillRepository(session)
            ),
            career_repository=SqlAlchemyCareerRepository(session),
            requirement_builder=SqlAlchemyJobRequirementBuilder(session, normalizer),
            normalizer=normalizer,
            semantic_matcher=matcher,
            matching_engine=RuleBasedMatchingEngine(normalizer, settings),
            gap_analysis=RuleBasedGapAnalysis(normalizer, settings.semantic_threshold),
            recommendation_repository=SqlAlchemyRecommendationRepository(session),
            session=session,
            runtime_settings=settings,
        )

    return create


class TransientProcessor:
    async def process(self, command):
        raise RuntimeError("controlled transient integration failure")

    async def close(self):
        return None


async def wait_for_consumer(channel) -> None:
    deadline = asyncio.get_running_loop().time() + 15
    while asyncio.get_running_loop().time() < deadline:
        queue = await channel.declare_queue(MAIN_QUEUE, passive=True)
        if queue.declaration_result.consumer_count > 0:
            return
        await asyncio.sleep(0.1)
    raise TimeoutError("matcher.match.requested consumer did not start")


async def create_result_queue(channel, routing_key: str):
    exchange = await channel.declare_exchange(EXCHANGE, aio_pika.ExchangeType.DIRECT, durable=True)
    queue = await channel.declare_queue(
        f"matcher.integration.{uuid.uuid4().hex}", exclusive=True, auto_delete=True
    )
    await queue.bind(exchange, routing_key=routing_key)
    return exchange, queue


async def receive(queue, timeout: float = 120) -> dict:
    message = await queue.get(timeout=timeout, fail=False)
    if message is None:
        raise TimeoutError(f"No event received from {queue.name}")
    async with message.process():
        return json.loads(message.body)


async def publish(exchange, task_id: str, user_id: str) -> None:
    await exchange.publish(
        aio_pika.Message(
            body=json.dumps({"taskId": task_id, "userId": user_id}).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key="match.requested",
    )


async def stop_consumer(consumer, task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await consumer.stop()


async def run() -> None:
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    request_exchange, matched_queue = await create_result_queue(channel, "career.matched")
    _, failed_queue = await create_result_queue(channel, "match.failed")
    publisher = AioPikaMatchResultPublisher(RABBITMQ_URL, EXCHANGE, RETRY_QUEUE, DLQ)

    consumer = AioPikaMatchRequestConsumer(
        RABBITMQ_URL,
        publisher,
        processor_factory(),
        EXCHANGE,
        MAIN_QUEUE,
        RETRY_QUEUE,
        DLQ,
        settings.rabbitmq_retry_limit,
    )
    consumer_task = asyncio.create_task(consumer.start())
    try:
        await wait_for_consumer(channel)
        before = await db_counts()
        print("DATABASE: localhost:5432/matcher_gap_test")
        print("COUNTS BEFORE:", before)

        await publish(request_exchange, "task_test_001", "user_test_001")
        success_event = await receive(matched_queue)
        await asyncio.sleep(0.2)
        success_counts = await db_counts()
        main_queue = await channel.declare_queue(MAIN_QUEUE, passive=True)
        print("SUCCESS EVENT:", success_event)
        print("SUCCESS COUNTS:", success_counts)
        print("SUCCESS MAIN QUEUE MESSAGES:", main_queue.declaration_result.message_count)

        await publish(request_exchange, "task_test_001", "user_test_001")
        duplicate_event = await receive(matched_queue)
        await asyncio.sleep(0.2)
        duplicate_counts = await db_counts()
        print("DUPLICATE EVENT:", duplicate_event)
        print("DUPLICATE COUNTS:", duplicate_counts)

        await publish(request_exchange, "task_missing_001", "user_test_001")
        failure_event = await receive(failed_queue)
        await asyncio.sleep(0.2)
        failure_counts = await db_counts()
        retry_queue = await channel.declare_queue(RETRY_QUEUE, passive=True)
        print("FAILURE EVENT:", failure_event)
        print("FAILURE COUNTS:", failure_counts)
        print("FAILURE RETRY QUEUE MESSAGES:", retry_queue.declaration_result.message_count)
    finally:
        await stop_consumer(consumer, consumer_task)

    transient_consumer = AioPikaMatchRequestConsumer(
        RABBITMQ_URL,
        publisher,
        lambda: TransientProcessor(),
        EXCHANGE,
        MAIN_QUEUE,
        RETRY_QUEUE,
        DLQ,
        settings.rabbitmq_retry_limit,
    )
    transient_task = asyncio.create_task(transient_consumer.start())
    try:
        await wait_for_consumer(channel)
        await publish(request_exchange, "task_transient_001", "user_test_001")
        deadline = asyncio.get_running_loop().time() + 20
        dlq = await channel.declare_queue(DLQ, passive=True)
        while dlq.declaration_result.message_count < 1:
            if asyncio.get_running_loop().time() >= deadline:
                raise TimeoutError("Transient message did not reach DLQ")
            await asyncio.sleep(0.25)
            dlq = await channel.declare_queue(DLQ, passive=True)
        print("DLQ MESSAGE COUNT:", dlq.declaration_result.message_count)
        print("RETRY LIMIT:", settings.rabbitmq_retry_limit)
    finally:
        await stop_consumer(transient_consumer, transient_task)

    print("COUNTS FINAL:", await db_counts())
    await publisher.close()
    await connection.close()


if __name__ == "__main__":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.Runner(loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())).run(run())
