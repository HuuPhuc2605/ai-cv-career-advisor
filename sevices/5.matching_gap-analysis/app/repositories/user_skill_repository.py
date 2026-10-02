from abc import ABC, abstractmethod
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import CandidateSkill


class UserSkillRepository(ABC):
    @abstractmethod
    async def upsert_for_analysis(
        self,
        user_id: str,
        cv_analysis_id: int,
        skills: list[CandidateSkill],
    ) -> None:
        """Persist normalized CV skills using the logical key."""
        raise NotImplementedError


class SqlAlchemyUserSkillRepository(UserSkillRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_for_analysis(
        self,
        user_id: str,
        cv_analysis_id: int,
        skills: list[CandidateSkill],
    ) -> None:
        for skill in skills:
            if skill.skill_id is None:
                continue
            existing = await self._session.execute(
                text(
                    """
                    SELECT id FROM user_skills
                    WHERE user_id = :user_id AND skill_id = :skill_id
                      AND cv_analysis_id = :cv_analysis_id
                    LIMIT 1
                    """
                ),
                {
                    "user_id": user_id,
                    "skill_id": skill.skill_id,
                    "cv_analysis_id": cv_analysis_id,
                },
            )
            existing_row = existing.mappings().first()
            params = {
                "user_id": user_id,
                "skill_id": skill.skill_id,
                "cv_analysis_id": cv_analysis_id,
                "proficiency": skill.proficiency,
            }
            if existing_row:
                await self._session.execute(
                    text("UPDATE user_skills SET proficiency = :proficiency, source = 'cv' WHERE id = :id"),
                    {"proficiency": skill.proficiency, "id": existing_row["id"]},
                )
            else:
                await self._session.execute(
                    text(
                        """
                        INSERT INTO user_skills
                            (id, user_id, skill_id, cv_analysis_id, proficiency, source)
                        VALUES (:id, :user_id, :skill_id, :cv_analysis_id, :proficiency, 'cv')
                        ON CONFLICT (user_id, skill_id, cv_analysis_id)
                        DO UPDATE SET proficiency = EXCLUDED.proficiency, source = 'cv'
                        """
                    ),
                    {"id": str(uuid4()), **params},
                )
