from abc import ABC, abstractmethod

from app.core.config import Settings, settings
from app.schemas import CandidateProfile, CareerRequirements, MatchScore, SemanticMatch
from app.services.skill_normalizer import SkillNormalizer


class MatchingEngine(ABC):
    @abstractmethod
    def score(
        self,
        candidate_profile: CandidateProfile,
        career_requirements: CareerRequirements,
        semantic_matches: dict[str, SemanticMatch],
    ) -> MatchScore:
        """Calculate exact, semantic and final scores."""
        raise NotImplementedError


class RuleBasedMatchingEngine(MatchingEngine):
    def __init__(
        self,
        normalizer: SkillNormalizer,
        runtime_settings: Settings = settings,
    ) -> None:
        if runtime_settings.semantic_threshold is None:
            raise ValueError("SEMANTIC_THRESHOLD must be configured")
        if runtime_settings.weight_exact is None or runtime_settings.weight_semantic is None:
            raise ValueError("WEIGHT_EXACT and WEIGHT_SEMANTIC must be configured")
        self._normalizer = normalizer
        self._threshold = runtime_settings.semantic_threshold
        self._weight_exact = runtime_settings.weight_exact
        self._weight_semantic = runtime_settings.weight_semantic

    def score(
        self,
        candidate_profile: CandidateProfile,
        career_requirements: CareerRequirements,
        semantic_matches: dict[str, SemanticMatch],
    ) -> MatchScore:
        candidate_names = {
            self._normalizer.normalize_name(skill.name)
            for skill in candidate_profile.skills
        }
        required_names = [
            self._normalizer.normalize_name(skill.name)
            for skill in career_requirements.skills
        ]
        exact_count = sum(name in candidate_names for name in required_names)
        total_required = len(required_names)
        exact_score = exact_count / total_required if total_required else 0.0

        semantic_hits = [
            match.cosine_score
            for match in semantic_matches.values()
            if match.cosine_score >= self._threshold
        ]
        semantic_score = sum(semantic_hits) / len(semantic_hits) if semantic_hits else 0.0
        final_score = self._weight_exact * exact_score + self._weight_semantic * semantic_score
        return MatchScore(
            exact_score=round(exact_score, 4),
            semantic_score=round(semantic_score, 4),
            final_score=round(final_score, 4),
        )
