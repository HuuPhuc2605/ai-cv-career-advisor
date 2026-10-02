from abc import ABC, abstractmethod

from app.schemas import CandidateSkill, RequiredSkill


PROFICIENCY_ORDER: dict[str, int] = {
    "none": 0,
    "basic": 1,
    "intermediate": 2,
    "advanced": 3,
}


class SkillNormalizer(ABC):
    @abstractmethod
    def normalize_name(self, skill_name: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def normalize_candidate_skills(
        self, skills: list[CandidateSkill]
    ) -> list[CandidateSkill]:
        raise NotImplementedError

    @abstractmethod
    def normalize_required_skills(
        self, skills: list[RequiredSkill]
    ) -> list[RequiredSkill]:
        raise NotImplementedError


class DefaultSkillNormalizer(SkillNormalizer):
    """Deterministic normalization shared by both sides of matching."""

    _ALIASES: dict[str, str] = {
        "reactjs": "react",
        "springboot": "spring boot",
        "restful api": "rest api",
    }

    def normalize_name(self, skill_name: str) -> str:
        normalized = " ".join(skill_name.strip().casefold().split())
        return self._ALIASES.get(normalized, normalized)

    def normalize_candidate_skills(
        self, skills: list[CandidateSkill]
    ) -> list[CandidateSkill]:
        deduplicated: dict[str, CandidateSkill] = {}
        for skill in skills:
            normalized_name = self.normalize_name(skill.name)
            candidate = skill.model_copy(update={"name": normalized_name})
            current = deduplicated.get(normalized_name)
            if current is None or PROFICIENCY_ORDER[candidate.proficiency] > PROFICIENCY_ORDER[current.proficiency]:
                deduplicated[normalized_name] = candidate
        return list(deduplicated.values())

    def normalize_required_skills(
        self, skills: list[RequiredSkill]
    ) -> list[RequiredSkill]:
        return [
            RequiredSkill(
                skill_id=skill.skill_id,
                name=self.normalize_name(skill.name),
                required_level=skill.required_level,
                importance=skill.importance,
                relation_type=skill.relation_type,
            )
            for skill in skills
        ]
