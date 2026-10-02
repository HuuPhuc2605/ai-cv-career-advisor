from abc import ABC, abstractmethod

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import CareerRequirements
from app.services.skill_normalizer import SkillNormalizer


class JobRequirementBuilder(ABC):
    @abstractmethod
    async def build(self, career_id: str) -> CareerRequirements:
        """Load required skills for one career."""
        raise NotImplementedError


class SqlAlchemyJobRequirementBuilder(JobRequirementBuilder):
    def __init__(self, session: AsyncSession, normalizer: SkillNormalizer) -> None:
        self._session = session
        self._normalizer = normalizer

    async def build(self, career_id: str) -> CareerRequirements:
        result = await self._session.execute(
            text(
                """
                SELECT c.id AS career_id, c.title, cs.skill_id, s.name,
                       cs.required_level, cs.importance, cs.relation_type
                FROM careers c
                INNER JOIN career_skills cs ON cs.career_id = c.id
                INNER JOIN skills s ON s.id = cs.skill_id
                WHERE c.id = :career_id
                ORDER BY cs.skill_id
                """
            ),
            {"career_id": career_id},
        )
        rows = list(result.mappings())
        if not rows:
            raise ValueError(f"Career requirements not found: {career_id}")
        from app.schemas import RequiredSkill

        return CareerRequirements(
            career_id=rows[0]["career_id"],
            title=rows[0]["title"],
            skills=[
                RequiredSkill(
                    skill_id=row["skill_id"],
                    name=self._normalizer.normalize_name(row["name"]),
                    required_level=row["required_level"],
                    importance=row["importance"],
                    relation_type=row["relation_type"],
                )
                for row in rows
            ],
        )
