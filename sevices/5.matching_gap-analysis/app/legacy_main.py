import asyncio
from contextlib import asynccontextmanager
from contextlib import suppress
import sys

from fastapi import FastAPI

from app.api.internal_router import router as internal_router
from app.consumers.match_request_consumer import (
	AioPikaMatchRequestConsumer,
	MatchingRequestProcessor,
)
from app.core.config import settings
from app.core.database import create_database
from app.core.logging import configure_logging
from app.publishers.match_result_publisher import AioPikaMatchResultPublisher
from app.repositories.career_repository import SqlAlchemyCareerRepository
from app.repositories.recommendation_repository import SqlAlchemyRecommendationRepository
from app.repositories.user_skill_repository import SqlAlchemyUserSkillRepository
from app.services.bert_semantic_matcher import LocalBertSemanticMatcher
from app.services.candidate_profile_builder import SqlAlchemyCandidateProfileBuilder
from app.services.gap_analysis import RuleBasedGapAnalysis
from app.services.job_requirement_builder import SqlAlchemyJobRequirementBuilder
from app.services.matching_engine import RuleBasedMatchingEngine
from app.services.skill_normalizer import DefaultSkillNormalizer


configure_logging()

if sys.platform == "win32":
	asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@asynccontextmanager
async def lifespan(app: FastAPI):
	if not settings.database_url or not settings.rabbitmq_url:
		raise RuntimeError("DATABASE_URL and RABBITMQ_URL must be configured")

	engine, session_factory = create_database(settings.database_url)
	publisher = AioPikaMatchResultPublisher(
		settings.rabbitmq_url,
		settings.rabbitmq_exchange,
		settings.rabbitmq_retry_queue,
		settings.rabbitmq_dead_letter_queue,
	)
	normalizer = DefaultSkillNormalizer()
	bert_matcher = LocalBertSemanticMatcher(settings)
	matching_engine = RuleBasedMatchingEngine(normalizer, settings)
	gap_analysis = RuleBasedGapAnalysis(normalizer, settings.semantic_threshold)

	def recommendation_repository_factory(session):
		return SqlAlchemyRecommendationRepository(session)

	def processor_factory() -> MatchingRequestProcessor:
		session = session_factory()
		return MatchingRequestProcessor(
			candidate_builder=SqlAlchemyCandidateProfileBuilder(
				session,
				normalizer,
				SqlAlchemyUserSkillRepository(session),
			),
			career_repository=SqlAlchemyCareerRepository(session),
			requirement_builder=SqlAlchemyJobRequirementBuilder(session, normalizer),
			normalizer=normalizer,
			semantic_matcher=bert_matcher,
			matching_engine=matching_engine,
			gap_analysis=gap_analysis,
			recommendation_repository=SqlAlchemyRecommendationRepository(session),
			session=session,
			runtime_settings=settings,
		)

	consumer = AioPikaMatchRequestConsumer(
		rabbitmq_url=settings.rabbitmq_url,
		publisher=publisher,
		processor_factory=processor_factory,
		exchange_name=settings.rabbitmq_exchange,
		queue_name=settings.rabbitmq_queue,
		retry_queue_name=settings.rabbitmq_retry_queue,
		dead_letter_queue_name=settings.rabbitmq_dead_letter_queue,
		retry_limit=settings.rabbitmq_retry_limit,
	)
	app.state.session_factory = session_factory
	app.state.engine = engine
	app.state.publisher = publisher
	app.state.recommendation_repository_factory = recommendation_repository_factory
	app.state.consumer = consumer
	consumer_task = asyncio.create_task(consumer.start())
	try:
		yield
	finally:
		consumer_task.cancel()
		with suppress(asyncio.CancelledError):
			await consumer_task
		await consumer.stop()
		await publisher.close()
		await engine.dispose()


app = FastAPI(title="Matcher & Gap Analysis Service", lifespan=lifespan)
app.include_router(internal_router)
