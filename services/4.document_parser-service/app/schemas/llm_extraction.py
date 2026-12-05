"""Provider-only schema; citation references never escape into public results."""
from functools import lru_cache
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.extracted_data import ExtractedCvData


class CitationReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    citation_id: str = Field(alias="citationId")


class CompactRequirement(BaseModel):
    description: str
    evidence: list[CitationReference] = Field(min_length=1)


class CompactExtraction(ExtractedCvData):
    evidence: list[CitationReference] = Field(min_length=1)
    requirements: list[CompactRequirement] = Field(default_factory=list)


@lru_cache(maxsize=8)
def extraction_schema(compact: bool, document_type: str | None = None) -> dict:
    """Build each provider schema once per worker process.

    Pydantic schema generation is pure for these fixed model variants and the
    returned object is only serialized by the HTTP provider. Caching removes
    repeated model introspection from every CV/JD request without caching any
    user document data.
    """
    schema = (CompactExtraction if compact else ExtractedCvData).model_json_schema(by_alias=True)
    # The provider contract must match the post-response evidence validator.
    # Otherwise valid schema output can omit evidence and always fail parsing.
    schema["properties"]["evidence"]["minItems"] = 1
    schema["properties"]["evidence"].pop("default", None)
    if "evidence" not in schema.setdefault("required", []):
        schema["required"].append("evidence")
    if compact:
        for name in ("sourceSegments", "schemaVersion", "documentType"):
            schema["properties"].pop(name, None)
        # JD education/experience belong in cited requirements, not candidate
        # history. Avoid asking the model to generate both representations.
        omitted = {"jd": ("education", "experience", "projects"),
                   "cv": ("requirements", "responsibilities")}.get(document_type, ())
        for name in omitted:
            schema["properties"].pop(name, None)
        schema["required"] = [name for name in schema["required"] if name not in omitted]
    return schema
