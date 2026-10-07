from dataclasses import dataclass

import pytest

from app.consumers.match_request_consumer import (
    AioPikaMatchRequestConsumer,
    MatchingRequestProcessor,
)
from app.core.config import Settings
from app.schemas import (
    CandidateProfile,
    CandidateSkill,
    CareerRequirements,
    MatchRequested,
    MatchFailed,
    MatchScore,
    RequiredSkill,
)
from app.services.candidate_profile_builder import CandidateProfileBuilder
from app.services.gap_analysis import GapAnalysis
from app.services.job_requirement_builder import JobRequirementBuilder
from app.services.matching_engine import MatchingEngine
from app.services.skill_normalizer import DefaultSkillNormalizer
from app.services.candidate_profile_builder import (
    CvAnalysisNotFoundError,
    CvAnalysisNotReadyError,
)


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeSession:
    def begin(self):
        return FakeTransaction()


class FakeCandidateBuilder(CandidateProfileBuilder):
    async def build(self, user_id: str, task_id: str) -> CandidateProfile:
        return CandidateProfile(
            user_id=user_id,
            cv_analysis_id=7,
            skills=[CandidateSkill(name="React", proficiency="advanced")],
        )


class FakeCareerRepository:
    async def list_eligible_careers(self) -> list[tuple[str, str]]:
        return [("career-1", "Backend")]


class FakeRequirementBuilder(JobRequirementBuilder):
    async def build(self, career_id: str) -> CareerRequirements:
        return CareerRequirements(
            career_id=career_id,
            title="Backend",
            skills=[
                RequiredSkill("react", "React", "advanced", None, "essential"),
                RequiredSkill("docker", "Docker", "intermediate", None, "optional"),
            ],
        )


class RecordingSemanticMatcher:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], list[str]]] = []

    def match_unmatched(
        self, candidate_skill_names: list[str], unmatched_required_skill_names: list[str]
    ) -> dict:
        self.calls.append((candidate_skill_names, unmatched_required_skill_names))
        return {}


class RecordingMatchingEngine(MatchingEngine):
    def __init__(self) -> None:
        self.calls = []

    def score(self, candidate_profile, career_requirements, semantic_matches) -> MatchScore:
        self.calls.append((candidate_profile, career_requirements, semantic_matches))
        return MatchScore(exact_score=0.5, semantic_score=0.0, final_score=0.3)


class FakeGapAnalysis(GapAnalysis):
    def analyze(self, candidate_profile, career_requirements, semantic_matches=None):
        return []


@dataclass
class FakeRecommendationRepository:
    calls: list[tuple[int, list, list]]

    async def replace_for_analysis(self, cv_analysis_id, recommendations, gaps):
        self.calls.append((cv_analysis_id, recommendations, gaps))


@pytest.mark.asyncio
async def test_match_requested_exact_match_is_excluded_from_bert_and_event_schema_is_valid():
    semantic_matcher = RecordingSemanticMatcher()
    matching_engine = RecordingMatchingEngine()
    repository = FakeRecommendationRepository([])
    processor = MatchingRequestProcessor(
        candidate_builder=FakeCandidateBuilder(),
        career_repository=FakeCareerRepository(),
        requirement_builder=FakeRequirementBuilder(),
        normalizer=DefaultSkillNormalizer(),
        semantic_matcher=semantic_matcher,
        matching_engine=matching_engine,
        gap_analysis=FakeGapAnalysis(),
        recommendation_repository=repository,
        session=FakeSession(),
        runtime_settings=Settings(top_n_careers=5),
    )

    event = await processor.process(MatchRequested(taskId="task-1", userId="user-1"))

    assert semantic_matcher.calls == [(["react"], ["docker"])]
    assert event.model_dump(by_alias=True) == {
        "taskId": "task-1",
        "recommendations": [
            {"careerId": "career-1", "title": "Backend", "score": 0.3, "rank": 1}
        ],
        "gaps": [],
    }
    assert repository.calls[0][0] == 7


def test_match_failed_uses_only_defined_reason_codes() -> None:
    reasons = {
        AioPikaMatchRequestConsumer._failure_details(ValueError("NO_CANDIDATE_SKILLS"))[0],
        AioPikaMatchRequestConsumer._failure_details(ValueError("CAREER_CATALOG_EMPTY"))[0],
        AioPikaMatchRequestConsumer._failure_details(CvAnalysisNotFoundError("missing"))[0],
        AioPikaMatchRequestConsumer._failure_details(CvAnalysisNotReadyError("pending"))[0],
        AioPikaMatchRequestConsumer._failure_details(RuntimeError("unexpected"))[0],
    }
    assert reasons == {
        "NO_CANDIDATE_SKILLS",
        "CAREER_CATALOG_EMPTY",
        "CV_ANALYSIS_NOT_FOUND",
        "CV_ANALYSIS_NOT_READY",
        "MATCH_FAILED",
    }

    event = MatchFailed(
        taskId="task-1",
        userId="user-1",
        reason="MATCH_FAILED",
        message="Matching process failed.",
    )
    assert event.model_dump(by_alias=True) == {
        "taskId": "task-1",
        "userId": "user-1",
        "reason": "MATCH_FAILED",
        "message": "Matching process failed.",
    }