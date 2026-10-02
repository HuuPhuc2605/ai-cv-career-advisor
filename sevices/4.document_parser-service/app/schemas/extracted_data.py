from pydantic import BaseModel, ConfigDict, Field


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


class ExtractedCvData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    education: list[Education]
    experience: list[Experience]
    skills: list[str]
