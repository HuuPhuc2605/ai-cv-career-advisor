from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable

from app.core.config import Settings, settings
from app.schemas import (
    CareerMatched,
    CareerRecommendation,
    MatchFailed,
    MatchRequested,
)
from app.services.bert_semantic_matcher import BertSemanticMatcher
from app.services.candidate_profile_builder import (
    CandidateProfileBuilder,
    CvAnalysisNotFoundError,
    CvAnalysisNotReadyError,
)
from app.services.gap_analysis import GapAnalysis
from app.services.job_requirement_builder import JobRequirementBuilder
from app.services.matching_engine import MatchingEngine
from app.services.skill_normalizer import SkillNormalizer
from app.repositories.career_repository import CareerRepository
from app.repositories.recommendation_repository import RecommendationRepository
from app.publishers.match_result_publisher import MatchResultPublisher


MatchRequestHandler = Callable[[MatchRequested], Awaitable[None]]


class MatchRequestConsumer(ABC):
    """RabbitMQ consumer for match.requested."""

    @abstractmethod
    async def start(self, handler: MatchRequestHandler) -> None:
        """Consume and ACK only after the handler succeeds."""
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        raise NotImplementedError


class MatchingRequestProcessor:
    """Application-layer pipeline for one match.requested command."""

    def __init__(
        self,
        candidate_builder: CandidateProfileBuilder,
        career_repository: CareerRepository,
        requirement_builder: JobRequirementBuilder,
        normalizer: SkillNormalizer,
        semantic_matcher: BertSemanticMatcher,
        matching_engine: MatchingEngine,
        gap_analysis: GapAnalysis,
        recommendation_repository: RecommendationRepository,
        session,
        runtime_settings: Settings = settings,
    ) -> None:
        self._candidate_builder = candidate_builder
        self._career_repository = career_repository
        self._requirement_builder = requirement_builder
        self._normalizer = normalizer
        self._semantic_matcher = semantic_matcher
        self._matching_engine = matching_engine
        self._gap_analysis = gap_analysis
        self._recommendation_repository = recommendation_repository
        self._session = session
        self._settings = runtime_settings

    async def process(self, command: MatchRequested) -> CareerMatched:
        async with self._session.begin():
            profile = await self._candidate_builder.build(command.user_id, command.task_id)
            careers = await self._career_repository.list_eligible_careers()
            if not careers:
                raise ValueError("CAREER_CATALOG_EMPTY")

            scored: list[tuple[CareerRecommendation, list]] = []
            for career_id, _title in careers:
                requirements = await self._requirement_builder.build(career_id)
                candidate_names = {
                    self._normalizer.normalize_name(skill.name)
                    for skill in profile.skills
                }
                required_names = [
                    self._normalizer.normalize_name(skill.name)
                    for skill in requirements.skills
                ]
                unmatched_required_names = [
                    name for name in required_names if name not in candidate_names
                ]
                semantic_matches = self._semantic_matcher.match_unmatched(
                    sorted(candidate_names),
                    unmatched_required_names,
                )
                score = self._matching_engine.score(
                    profile, requirements, semantic_matches
                )
                gaps = self._gap_analysis.analyze(
                    profile, requirements, semantic_matches
                )
                scored.append(
                    (
                        CareerRecommendation(
                            careerId=career_id,
                            title=requirements.title,
                            score=score.final_score,
                            rank=0,
                        ),
                        gaps,
                    )
                )

            scored.sort(key=lambda item: (-item[0].score, item[0].career_id))
            selected = []
            for rank, (recommendation, gaps) in enumerate(
                scored[: self._settings.top_n_careers], start=1
            ):
                selected.append(
                    (
                        recommendation.model_copy(update={"rank": rank}),
                        gaps,
                    )
                )
            recommendations = [item[0] for item in selected]
            gaps = [gap for _, career_gaps in selected for gap in career_gaps]
            await self._recommendation_repository.replace_for_analysis(
                profile.cv_analysis_id, recommendations, gaps
            )
        return CareerMatched(
            taskId=command.task_id,
            recommendations=recommendations,
            gaps=gaps,
        )

    async def close(self) -> None:
        await self._session.close()


class AioPikaMatchRequestConsumer(MatchRequestConsumer):
    def __init__(
        self,
        rabbitmq_url: str,
        publisher: MatchResultPublisher,
        processor_factory: Callable[[], MatchingRequestProcessor],
        exchange_name: str = "career_matching",
        queue_name: str = "matcher.match.requested",
        retry_queue_name: str = "matcher.match.requested.retry",
        dead_letter_queue_name: str = "matcher.match.requested.dlq",
        retry_limit: int = 3,
    ) -> None:
        self._url = rabbitmq_url
        self._publisher = publisher
        self._processor_factory = processor_factory
        self._exchange_name = exchange_name
        self._queue_name = queue_name
        self._retry_queue_name = retry_queue_name
        self._dead_letter_queue_name = dead_letter_queue_name
        self._retry_limit = retry_limit
        self._connection = None

    async def start(self, handler: MatchRequestHandler | None = None) -> None:
        import aio_pika

        self._connection = await aio_pika.connect_robust(self._url)
        channel = await self._connection.channel()
        exchange = await channel.declare_exchange(
            self._exchange_name, aio_pika.ExchangeType.DIRECT, durable=True
        )
        retry_queue = await channel.declare_queue(
            self._retry_queue_name,
            durable=True,
            arguments={
                "x-message-ttl": 1000,
                "x-dead-letter-exchange": self._exchange_name,
                "x-dead-letter-routing-key": "match.requested",
            },
        )
        await channel.declare_queue(
            self._dead_letter_queue_name, durable=True
        )
        queue = await channel.declare_queue(self._queue_name, durable=True)
        await queue.bind(exchange, routing_key="match.requested")
        async with queue.iterator() as messages:
            async for message in messages:
                async with message.process(requeue=False):
                    command = MatchRequested.model_validate_json(message.body)
                    processor: MatchingRequestProcessor | None = None
                    try:
                        processor = self._processor_factory()
                        event = await handler(command) if handler else await processor.process(command)
                        if event is not None:
                            await self._publisher.publish_matched(event)
                    except Exception as exc:
                        if self._is_business_failure(exc):
                            reason, failure_message = self._failure_details(exc)
                            await self._publisher.publish_failed(
                                MatchFailed(
                                    taskId=command.task_id,
                                    userId=command.user_id,
                                    reason=reason,
                                    message=failure_message,
                                )
                            )
                            continue
                        retry_count = int(message.headers.get("x-retry-count", 0))
                        if retry_count < self._retry_limit:
                            await self._publisher.publish_retry(
                                {"taskId": command.task_id, "userId": command.user_id},
                                retry_count + 1,
                            )
                        else:
                            await self._publisher.publish_dead_letter(
                                {"taskId": command.task_id, "userId": command.user_id},
                                "retry_limit_exceeded",
                            )
                    finally:
                        if handler is None and processor is not None:
                            await processor.close()

    async def stop(self) -> None:
        if self._connection is not None:
            await self._connection.close()

    @staticmethod
    def _is_business_failure(error: Exception) -> bool:
        return isinstance(error, (CvAnalysisNotFoundError, CvAnalysisNotReadyError)) or (
            isinstance(error, ValueError)
            and str(error) in {"NO_CANDIDATE_SKILLS", "CAREER_CATALOG_EMPTY"}
        )

    @staticmethod
    def _failure_details(error: Exception) -> tuple[str, str]:
        if isinstance(error, CvAnalysisNotFoundError):
            return "CV_ANALYSIS_NOT_FOUND", str(error)
        if isinstance(error, CvAnalysisNotReadyError):
            return "CV_ANALYSIS_NOT_READY", str(error)
        message = str(error)
        if message in {"NO_CANDIDATE_SKILLS", "CAREER_CATALOG_EMPTY"}:
            return message, message
        return "MATCH_FAILED", "Matching process failed."
