"""Versioned evidence-level matching; all percentages describe the scoring rubric."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Source(StrictModel):
    # Parser also supplies page/paragraph/location metadata; identity/text are canonical.
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    source_id: str = Field(alias="sourceId", min_length=1, max_length=200)
    text: str = Field(max_length=30000)


class Citation(StrictModel):
    source_id: str = Field(alias="sourceId", min_length=1)
    quote: str = Field(min_length=1, max_length=3000)


class JdRequirement(StrictModel):
    description: str = Field(min_length=1, max_length=3000)
    evidence: list[Citation] = Field(min_length=1, max_length=20)


class Document(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    document_type: Literal["cv", "jd"] = Field(alias="documentType")
    skills: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default_factory=list, max_length=300)
    source_segments: list[Source] = Field(alias="sourceSegments", min_length=1, max_length=100)
    requirements: list[JdRequirement] = Field(default_factory=list, max_length=300)
    education: list[dict] = Field(default_factory=list)
    experience: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    # Parser identity fields; only used to keep these lines out of matching evidence.
    name: str | None = Field(default=None, max_length=300)
    contact: dict | None = None

    def identity(self) -> list[str]:
        values = [self.name] + [v for v in (self.contact or {}).values() if isinstance(v, str)]
        return [v.strip() for v in values if v and len(v.strip()) >= 3]

    @model_validator(mode="after")
    def bounded_text(self):
        if sum(len(source.text) for source in self.source_segments) > 100000:
            raise ValueError("Document text limit exceeded")
        return self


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
    verification_status: Literal['verified', 'unverified', 'unsupported'] | None = Field(default=None, alias='verificationStatus')
    # Optional (rubric v3.1+): why a requirement is not met, and how a met was established.
    gap: Literal['missing_part', 'years_short', 'in_progress', 'degree_mismatch', 'level_unverifiable',
                 'condition_unverifiable', 'related_only', 'not_found'] | None = None
    gap_detail: str | None = Field(default=None, alias='gapDetail', max_length=300)
    basis: Literal['explicit', 'implied'] | None = None
    basis_detail: str | None = Field(default=None, alias='basisDetail', max_length=300)
    # Optional: 'verified' quotes were checked by the rules; 'related' quotes are retrieval-only hints.
    evidence_kind: Literal['verified', 'related'] | None = Field(default=None, alias='evidenceKind')


class MatchResult(StrictModel):
    score: float = Field(ge=0, le=100)
    score_version: str = Field(alias="scoreVersion")
    model_revision: str = Field(alias="modelRevision")
    related_threshold: float = Field(alias="relatedThreshold", ge=0, le=1)
    category_weights: dict[str, float] = Field(alias="categoryWeights")
    requirements: list[RequirementResult]
    category_scores: dict[str, float] = Field(alias="categoryScores")
    mandatory_gaps: list[str] = Field(alias="mandatoryGaps")
    warnings: list[str]
