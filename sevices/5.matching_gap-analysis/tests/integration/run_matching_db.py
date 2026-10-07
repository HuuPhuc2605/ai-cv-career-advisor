import asyncio
import selectors
import sys
from pathlib import Path

from sqlalchemy import text


SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

from app.consumers.match_request_consumer import MatchingRequestProcessor
from app.core.config import Settings
from app.core.database import create_database
from app.repositories.career_repository import SqlAlchemyCareerRepository
from app.repositories.recommendation_repository import SqlAlchemyRecommendationRepository
from app.repositories.user_skill_repository import SqlAlchemyUserSkillRepository
from app.schemas import MatchRequested, SemanticMatch
from app.services.bert_semantic_matcher import LocalBertSemanticMatcher
from app.services.candidate_profile_builder import SqlAlchemyCandidateProfileBuilder
from app.services.gap_analysis import RuleBasedGapAnalysis
from app.services.job_requirement_builder import SqlAlchemyJobRequirementBuilder
from app.services.matching_engine import RuleBasedMatchingEngine
from app.services.skill_normalizer import DefaultSkillNormalizer


TEST_DATABASE_URL = (
    "postgresql+psycopg://matcher_test:matcher_test@localhost:5432/matcher_gap_test"
)
settings = Settings(
    _env_file=SERVICE_ROOT / "tests" / "integration" / ".env.integration",
    database_url=TEST_DATABASE_URL,
)


class RecordingSemanticMatcher:
    def __init__(self, delegate: LocalBertSemanticMatcher) -> None:
        self.delegate = delegate
        self.calls: list[tuple[list[str], list[str]]] = []

    def match_unmatched(
        self,
        candidate_skill_names: list[str],
        unmatched_required_skill_names: list[str],
    ) -> dict[str, SemanticMatch]:
        self.calls.append((candidate_skill_names, unmatched_required_skill_names))
        return self.delegate.match_unmatched(
            candidate_skill_names,
            unmatched_required_skill_names,
        )


async def counts(connection) -> dict[str, int]:
    result: dict[str, int] = {}
    for table in (
        "user_skills",
        "career_recommendations",
        "skill_gaps",
    ):
        result[table] = (
            await connection.execute(text(f"SELECT COUNT(*) FROM {table}"))
        ).scalar_one()
    return result


async def rows(connection) -> tuple[list[dict], list[dict], list[dict]]:
    recommendations = list(
        (
            await connection.execute(
                text(
                    """
                    SELECT cr.career_id, cr.matching_score, cr.rank
                    FROM career_recommendations cr
                    INNER JOIN cv_analyses ca ON ca.id = cr.cv_analysis_id
                    WHERE ca.task_id = :task_id
                    ORDER BY cr.rank
                    """
                ),
                {"task_id": "task_test_001"},
            )
        ).mappings()
    )
    gaps = list(
        (
            await connection.execute(
                text(
                    """
                    SELECT sg.skill_id, s.name, sg.current_level,
                           sg.required_level, sg.priority
                    FROM skill_gaps sg
                    INNER JOIN skills s ON s.id = sg.skill_id
                    INNER JOIN career_recommendations cr
                        ON cr.id = sg.recommendation_id
                    INNER JOIN cv_analyses ca ON ca.id = cr.cv_analysis_id
                    WHERE ca.task_id = :task_id
                    ORDER BY sg.priority, sg.skill_id
                    """
                ),
                {"task_id": "task_test_001"},
            )
        ).mappings()
    )
    user_skills = list(
        (
            await connection.execute(
                text(
                    """
                    SELECT us.skill_id, s.name, us.proficiency, us.source
                    FROM user_skills us
                    INNER JOIN skills s ON s.id = us.skill_id
                    INNER JOIN cv_analyses ca ON ca.id = us.cv_analysis_id
                    WHERE ca.task_id = :task_id
                    ORDER BY us.skill_id
                    """
                ),
                {"task_id": "task_test_001"},
            )
        ).mappings()
    )
    return recommendations, gaps, user_skills


def create_processor(session, semantic_matcher):
    normalizer = DefaultSkillNormalizer()
    return MatchingRequestProcessor(
        candidate_builder=SqlAlchemyCandidateProfileBuilder(
            session,
            normalizer,
            SqlAlchemyUserSkillRepository(session),
        ),
        career_repository=SqlAlchemyCareerRepository(session),
        requirement_builder=SqlAlchemyJobRequirementBuilder(session, normalizer),
        normalizer=normalizer,
        semantic_matcher=semantic_matcher,
        matching_engine=RuleBasedMatchingEngine(normalizer, settings),
        gap_analysis=RuleBasedGapAnalysis(normalizer, settings.semantic_threshold),
        recommendation_repository=SqlAlchemyRecommendationRepository(session),
        session=session,
        runtime_settings=settings,
    )


async def run() -> None:
    if not settings.database_url:
        raise RuntimeError("Test DATABASE_URL is not configured")
    engine, session_factory = create_database(settings.database_url)
    try:
        async with engine.connect() as connection:
            before = await counts(connection)
            print("DATABASE:", settings.database_url.rsplit("@", 1)[-1])
            print("COUNTS BEFORE:", before)

        real_matcher = LocalBertSemanticMatcher(settings)
        recording_matcher = RecordingSemanticMatcher(real_matcher)
        command = MatchRequested(taskId="task_test_001", userId="user_test_001")
        events = []

        for attempt in (1, 2):
            session = session_factory()
            processor = create_processor(session, recording_matcher)
            try:
                event = await processor.process(command)
                events.append(event)
                print(f"ATTEMPT {attempt}: career.matched pipeline completed")
                print("EVENT:", event.model_dump(by_alias=True))
            finally:
                await processor.close()

        async with engine.connect() as connection:
            after = await counts(connection)
            recommendations, gaps, user_skills = await rows(connection)
            print("COUNTS AFTER:", after)
            print("RECOMMENDATIONS:", [dict(row) for row in recommendations])
            print("GAPS:", [dict(row) for row in gaps])
            print("USER_SKILLS:", [dict(row) for row in user_skills])

        print("BERT CALLS:", recording_matcher.calls)
        print("EVENT COUNT:", len(events))
        print("IDEMPOTENCY COUNTS STABLE:", after == before | {
            "user_skills": 3,
            "career_recommendations": 1,
            "skill_gaps": 0,
        })
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.Runner(loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())).run(run())
