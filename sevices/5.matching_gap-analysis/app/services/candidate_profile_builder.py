from abc import ABC, abstractmethod
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import CandidateProfile, CandidateSkill
from app.services.skill_normalizer import SkillNormalizer


class CvAnalysisNotFoundError(RuntimeError):
    pass


class CvAnalysisNotReadyError(RuntimeError):
    pass


class CandidateProfileBuilder(ABC):
    @abstractmethod
    async def build(self, user_id: str, task_id: str) -> CandidateProfile:
        """Build and persist the normalized candidate profile."""
        raise NotImplementedError


class SqlAlchemyCandidateProfileBuilder(CandidateProfileBuilder):
    def __init__(self, session: AsyncSession, normalizer: SkillNormalizer, user_skill_repository) -> None:
        self._session = session
        self._normalizer = normalizer
        self._user_skill_repository = user_skill_repository
        self._logger = logging.getLogger(__name__)

    async def build(self, user_id: str, task_id: str) -> CandidateProfile:
        result = await self._session.execute(
            text(
                """
                SELECT ca.id, ca.status, ca.extracted_data
                FROM cv_analyses ca
                INNER JOIN cvs c ON c.id = ca.cv_id
                WHERE c.user_id = :user_id AND ca.task_id = :task_id
                ORDER BY ca.created_at DESC, ca.id DESC
                LIMIT 1
                """
            ),
            {"user_id": user_id, "task_id": task_id},
        )
        row = result.mappings().first()
        if row is None:
            raise CvAnalysisNotFoundError(f"No CV analysis found for task {task_id}")
        if row["status"] != "DONE":
            raise CvAnalysisNotReadyError(f"CV analysis for task {task_id} is not DONE")

        raw_data: dict[str, Any] = row["extracted_data"] or {}
        raw_skills = raw_data.get("skills") or []
        skills = self._normalizer.normalize_candidate_skills(
            [CandidateSkill.model_validate(skill) for skill in raw_skills]
        )
        mapped_skills = await self._map_to_catalog(skills)
        if not mapped_skills:
            raise ValueError("NO_CANDIDATE_SKILLS")
        await self._user_skill_repository.upsert_for_analysis(
            user_id=user_id,
            cv_analysis_id=row["id"],
            skills=mapped_skills,
        )
        return CandidateProfile(user_id=user_id, cv_analysis_id=row["id"], skills=mapped_skills)

    async def _map_to_catalog(self, skills: list[CandidateSkill]) -> list[CandidateSkill]:
        result = await self._session.execute(text("SELECT id, name FROM skills"))
        catalog = {
            self._normalizer.normalize_name(row["name"]): row["id"]
            for row in result.mappings()
        }
        mapped: list[CandidateSkill] = []
        for skill in skills:
            if skill.name not in catalog:
                self._logger.warning("Ignoring unmapped candidate skill: %s", skill.name)
                continue
            mapped.append(skill.model_copy(update={"skill_id": catalog[skill.name]}))
        return mapped
