from enum import Enum
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CvParseRequested(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    file_url: str = Field(alias="fileUrl", min_length=1)
    file_type: Literal["pdf", "docx"] = Field(alias="fileType")
    event_id: str | None = Field(default=None, alias="eventId")
    user_id: str | None = Field(default=None, alias="userId")
    attempt: int = Field(default=0, ge=0)
    document_version: int = Field(default=1, alias="documentVersion", ge=1)
    schema_version: Literal["1.0", "2.0"] = Field(default="1.0", alias="schemaVersion")
    document_type: Literal["cv", "jd"] = Field(default="cv", alias="documentType")

    @field_validator("file_type", "document_type", mode="before")
    @classmethod
    def normalize_document_values(cls, value):
        # Storage/Workflow integrations historically emitted uppercase enums.
        # Normalize at the contract boundary so PDF is never parsed as DOCX.
        return value.lower() if isinstance(value, str) else value


class CvParsed(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    extracted_data: "ExtractedCvData" = Field(alias="extractedData")
    event_id: str | None = Field(default=None, alias="eventId")
    attempt: int = Field(default=0, ge=0)
    document_version: int = Field(default=1, alias="documentVersion", ge=1)


class ParseFailureReason(str, Enum):
    CV_FILE_TYPE_NOT_SUPPORTED = "CV_FILE_TYPE_NOT_SUPPORTED"
    CV_FILE_TOO_LARGE = "CV_FILE_TOO_LARGE"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_RESPONSE_INVALID = "LLM_RESPONSE_INVALID"
    FILE_INVALID = "FILE_INVALID"
    FILE_SOURCE_FORBIDDEN = "FILE_SOURCE_FORBIDDEN"
    FILE_DOWNLOAD_FAILED = "FILE_DOWNLOAD_FAILED"
    FILE_STORAGE_FAILED = "FILE_STORAGE_FAILED"
    TEXT_EXTRACTION_FAILED = "TEXT_EXTRACTION_FAILED"
    DOCUMENT_TEXT_EMPTY = "DOCUMENT_TEXT_EMPTY"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    LLM_MODEL_UNAVAILABLE = "LLM_MODEL_UNAVAILABLE"
    LLM_QUOTA_EXHAUSTED = "LLM_QUOTA_EXHAUSTED"
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    DOCUMENT_VERSION_CONFLICT = "DOCUMENT_VERSION_CONFLICT"
    PROCESSING_ERROR = "PROCESSING_ERROR"


class CvParseFailed(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    reason: ParseFailureReason
    message: str = ""
    event_id: str | None = Field(default=None, alias="eventId")
    attempt: int = Field(default=0, ge=0)
    document_version: int = Field(default=1, alias="documentVersion", ge=1)


from app.schemas.extracted_data import ExtractedCvData
CvParsed.model_rebuild()
