from abc import ABC, abstractmethod

from app.schemas import CandidateProfile, CareerRequirements, SemanticMatch, SkillGap
from app.services.skill_normalizer import PROFICIENCY_ORDER, SkillNormalizer


class GapAnalysis(ABC):
    @abstractmethod
    def analyze(
        self,
        candidate_profile: CandidateProfile,
        career_requirements: CareerRequirements,
        semantic_matches: dict[str, SemanticMatch] | None = None,
    ) -> list[SkillGap]:
        """Return rule-based gaps; BERT must not infer proficiency."""
        raise NotImplementedError


class RuleBasedGapAnalysis(GapAnalysis):
    def __init__(self, normalizer: SkillNormalizer, semantic_threshold: float) -> None:
        self._normalizer = normalizer
        self._semantic_threshold = semantic_threshold

    def analyze(
        self,
        candidate_profile: CandidateProfile,
        career_requirements: CareerRequirements,
        semantic_matches: dict[str, SemanticMatch] | None = None,
    ) -> list[SkillGap]:
        semantic_matches = semantic_matches or {}
        candidate_by_name = {
            self._normalizer.normalize_name(skill.name): skill
            for skill in candidate_profile.skills
        }
        gaps: list[SkillGap] = []
        for required in career_requirements.skills:
            if required.required_level is None:
                continue
            required_name = self._normalizer.normalize_name(required.name)
            candidate = candidate_by_name.get(required_name)
            semantic_match = semantic_matches.get(required_name)
            if semantic_match is not None and semantic_match.cosine_score < self._semantic_threshold:
                semantic_match = None
            if candidate is None and semantic_match is not None:
                candidate = candidate_by_name.get(
                    self._normalizer.normalize_name(semantic_match.candidate_name)
                )

            current_level = candidate.proficiency if candidate else "none"
            if PROFICIENCY_ORDER[current_level] >= PROFICIENCY_ORDER[required.required_level]:
                continue
            if required.relation_type == "essential":
                priority = 1
            elif required.relation_type == "optional":
                priority = 2
            else:
                continue
            gaps.append(
                SkillGap(
                    careerId=career_requirements.career_id,
                    skillId=required.skill_id,
                    skillName=required.name,
                    currentLevel=current_level,
                    requiredLevel=required.required_level,
                    priority=priority,
                )
            )
        return sorted(gaps, key=lambda gap: (gap.priority, gap.skill_id))
