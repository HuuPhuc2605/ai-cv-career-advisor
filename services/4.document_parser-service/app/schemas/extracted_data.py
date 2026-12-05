from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class Education(BaseModel):
    model_config = ConfigDict(extra="ignore")

    school: str | None = None
    degree: str | None = None
    year: int | None = None


class Experience(BaseModel):
    model_config = ConfigDict(extra="ignore")

    company: str | None = None
    role: str | None = None
    years: float | None = None
    description: str | None = None
    achievements: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list, alias="sourceIds")


class Project(BaseModel):
    name: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list, alias="sourceIds")


class Evidence(BaseModel):
    source_id: str = Field(alias="sourceId")
    quote: str


class Contact(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phone: str | None = None
    email: str | None = None
    address: str | None = None
    github: str | None = None
    linkedin: str | None = None
    website: str | None = None
    other: str | None = None


class Requirement(BaseModel):
    description: str
    evidence: list[Evidence] = Field(min_length=1)


class ExtractedCvData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    education: list[Education]
    experience: list[Experience]
    skills: list[str]
    name: str | None = None
    target_role: str | None = Field(default=None, alias="targetRole")
    contact: Contact | None = None
    summary: str | None = None
    achievements: list[str] = Field(default_factory=list)
    # `language` is the document language; this field stores the candidate's
    # language/proficiency entries for CV Builder.
    languages: list[str] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    language: Literal["vi", "en", "mixed", "unknown"] = "unknown"
    document_type: Literal["cv", "jd"] = Field(default="cv", alias="documentType")
    requirements: list[Requirement] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    source_segments: list[dict[str, object]] = Field(default_factory=list, alias="sourceSegments")
    warnings: list[str] = Field(default_factory=list)
    schema_version: str = Field(default="2.0", alias="schemaVersion")
