from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field


Proficiency = Literal["none", "basic", "intermediate", "advanced"]
RelationType = Literal["essential", "optional"]


class MatchRequested(BaseModel):
    task_id: str = Field(alias="taskId")
    user_id: str = Field(alias="userId")


class CandidateSkill(BaseModel):
    name: str
    proficiency: Proficiency
    skill_id: str | None = None


class CareerRecommendation(BaseModel):
    career_id: str = Field(alias="careerId")
    title: str
    score: float
    rank: int


class SkillGap(BaseModel):
    career_id: str = Field(alias="careerId")
    skill_id: str = Field(alias="skillId")
    skill_name: str = Field(alias="skillName")
    current_level: Proficiency = Field(alias="currentLevel")
    required_level: Proficiency = Field(alias="requiredLevel")
    priority: int


class CareerMatched(BaseModel):
    task_id: str = Field(alias="taskId")
    recommendations: list[CareerRecommendation]
    gaps: list[SkillGap]


class MatchFailed(BaseModel):
    task_id: str = Field(alias="taskId")
    user_id: str = Field(alias="userId")
    reason: str
    message: str


@dataclass(frozen=True)
class CandidateProfile:
    user_id: str
    cv_analysis_id: int
    skills: list[CandidateSkill]


@dataclass(frozen=True)
class RequiredSkill:
    skill_id: str
    name: str
    required_level: Proficiency | None
    importance: float | None
    relation_type: str | None


@dataclass(frozen=True)
class CareerRequirements:
    career_id: str
    title: str
    skills: list[RequiredSkill]


@dataclass(frozen=True)
class MatchScore:
    exact_score: float
    semantic_score: float
    final_score: float


@dataclass(frozen=True)
class SemanticMatch:
    required_name: str
    candidate_name: str
    cosine_score: float
