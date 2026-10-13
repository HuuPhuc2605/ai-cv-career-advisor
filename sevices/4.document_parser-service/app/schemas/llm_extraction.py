"""Provider-only schema; citation references never escape into public results."""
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


def extraction_schema(compact: bool) -> dict:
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
    return schema
