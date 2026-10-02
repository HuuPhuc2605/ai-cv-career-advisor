from abc import ABC, abstractmethod
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import CareerRecommendation, SkillGap


class RecommendationRepository(ABC):
    @abstractmethod
    async def replace_for_analysis(
        self,
        cv_analysis_id: int,
        recommendations: list[CareerRecommendation],
        gaps: list[SkillGap],
    ) -> None:
        """Replace recommendations and gaps in one transaction."""
        raise NotImplementedError

    @abstractmethod
    async def get_latest_for_user(
        self, user_id: str
    ) -> tuple[list[CareerRecommendation], list[SkillGap]]:
        raise NotImplementedError

    @abstractmethod
    async def get_user_id_for_task(self, task_id: str) -> str | None:
        raise NotImplementedError


class SqlAlchemyRecommendationRepository(RecommendationRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def replace_for_analysis(
        self,
        cv_analysis_id: int,
        recommendations: list[CareerRecommendation],
        gaps: list[SkillGap],
    ) -> None:
        await self._session.execute(
            text(
                """
                DELETE FROM skill_gaps
                WHERE recommendation_id IN (
                    SELECT id FROM career_recommendations
                    WHERE cv_analysis_id = :cv_analysis_id
                )
                """
            ),
            {"cv_analysis_id": cv_analysis_id},
        )
        await self._session.execute(
            text("DELETE FROM career_recommendations WHERE cv_analysis_id = :cv_analysis_id"),
            {"cv_analysis_id": cv_analysis_id},
        )
        recommendation_ids: dict[str, str] = {}
        for recommendation in recommendations:
            recommendation_id = str(uuid4())
            recommendation_ids[recommendation.career_id] = recommendation_id
            await self._session.execute(
                text(
                    """
                    INSERT INTO career_recommendations
                        (id, cv_analysis_id, career_id, matching_score, rank)
                    VALUES (:id, :cv_analysis_id, :career_id, :matching_score, :rank)
                    """
                ),
                {
                    "id": recommendation_id,
                    "cv_analysis_id": cv_analysis_id,
                    "career_id": recommendation.career_id,
                    "matching_score": recommendation.score,
                    "rank": recommendation.rank,
                },
            )
        for gap in gaps:
            recommendation_id = recommendation_ids[gap.career_id]
            await self._session.execute(
                text(
                    """
                    INSERT INTO skill_gaps
                        (id, recommendation_id, skill_id, current_level, required_level, priority)
                    VALUES (:id, :recommendation_id, :skill_id, :current_level,
                            :required_level, :priority)
                    """
                ),
                {
                    "id": str(uuid4()),
                    "recommendation_id": recommendation_id,
                    "skill_id": gap.skill_id,
                    "current_level": gap.current_level,
                    "required_level": gap.required_level,
                    "priority": gap.priority,
                },
            )

    async def get_latest_for_user(
        self, user_id: str
    ) -> tuple[list[CareerRecommendation], list[SkillGap]]:
        result = await self._session.execute(
            text(
                """
                SELECT cr.career_id, c.title, cr.matching_score, cr.rank,
                       sg.skill_id, s.name AS skill_name, sg.current_level,
                       sg.required_level, sg.priority
                FROM career_recommendations cr
                INNER JOIN cv_analyses ca ON ca.id = cr.cv_analysis_id
                INNER JOIN cvs cv ON cv.id = ca.cv_id
                INNER JOIN careers c ON c.id = cr.career_id
                LEFT JOIN skill_gaps sg ON sg.recommendation_id = cr.id
                LEFT JOIN skills s ON s.id = sg.skill_id
                WHERE cv.user_id = :user_id
                  AND ca.id = (
                      SELECT ca2.id
                      FROM cv_analyses ca2
                      INNER JOIN cvs cv2 ON cv2.id = ca2.cv_id
                      WHERE cv2.user_id = :user_id
                      ORDER BY ca2.created_at DESC, ca2.id DESC
                      LIMIT 1
                  )
                ORDER BY cr.rank, sg.priority, sg.skill_id
                """
            ),
            {"user_id": user_id},
        )
        recommendations: list[CareerRecommendation] = []
        gaps: list[SkillGap] = []
        seen: set[str] = set()
        for row in result.mappings():
            if row["career_id"] not in seen:
                seen.add(row["career_id"])
                recommendations.append(
                    CareerRecommendation(
                        careerId=row["career_id"], title=row["title"],
                        score=row["matching_score"], rank=row["rank"]
                    )
                )
            if row["skill_id"] is not None:
                gaps.append(
                    SkillGap(
                        careerId=row["career_id"], skillId=row["skill_id"],
                        skillName=row["skill_name"], currentLevel=row["current_level"],
                        requiredLevel=row["required_level"], priority=row["priority"]
                    )
                )
        return recommendations, gaps

    async def get_user_id_for_task(self, task_id: str) -> str | None:
        result = await self._session.execute(
            text(
                """
                SELECT cv.user_id
                FROM cv_analyses ca
                INNER JOIN cvs cv ON cv.id = ca.cv_id
                WHERE ca.task_id = :task_id
                ORDER BY ca.created_at DESC, ca.id DESC
                LIMIT 1
                """
            ),
            {"task_id": task_id},
        )
        row = result.mappings().first()
        return row["user_id"] if row else None
