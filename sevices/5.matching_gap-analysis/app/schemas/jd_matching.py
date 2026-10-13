"""Versioned evidence-level matching; all percentages describe the scoring rubric."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Source(StrictModel):
    source_id: str = Field(alias="sourceId", min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=30000)


class Citation(StrictModel):
    source_id: str = Field(alias="sourceId", min_length=1)
    quote: str = Field(min_length=1, max_length=3000)


class JdRequirement(StrictModel):
    description: str = Field(min_length=1, max_length=3000)
    evidence: list[Citation] = Field(min_length=1, max_length=20)


class Document(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    document_type: Literal["cv", "jd"] = Field(alias="documentType")
    skills: list[str] = Field(default_factory=list, max_length=300)
    source_segments: list[Source] = Field(alias="sourceSegments", min_length=1, max_length=100)
    requirements: list[JdRequirement] = Field(default_factory=list, max_length=100)
    education: list[dict] = Field(default_factory=list)
    experience: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)


class RequirementResult(StrictModel):
    id: str
    description: str
    category: Literal["skills", "experience", "education", "other"]
    mandatory: bool
    outcome: Literal["met", "partial", "not_evidenced"]
    points: float = Field(ge=0, le=1)
    evidence: list[Citation]
    jd_evidence: list[Citation] = Field(alias="jdEvidence")
    reason: str
    similarity: float | None = Field(default=None, ge=-1, le=1)


class MatchResult(StrictModel):
    score: float = Field(ge=0, le=100)
    score_version: str = Field(alias="scoreVersion")
    model_revision: str = Field(alias="modelRevision")
    requirements: list[RequirementResult]
    category_scores: dict[str, float] = Field(alias="categoryScores")
    mandatory_gaps: list[str] = Field(alias="mandatoryGaps")
    warnings: list[str]
