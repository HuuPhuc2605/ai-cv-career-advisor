from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CvParseRequested(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    file_url: str = Field(alias="fileUrl", min_length=1)
    file_type: Literal["pdf", "docx"] = Field(alias="fileType")


class CvParsed(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    extracted_data: "ExtractedCvData" = Field(alias="extractedData")


class ParseFailureReason(str, Enum):
    CV_FILE_TYPE_NOT_SUPPORTED = "CV_FILE_TYPE_NOT_SUPPORTED"
    CV_FILE_TOO_LARGE = "CV_FILE_TOO_LARGE"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_RESPONSE_INVALID = "LLM_RESPONSE_INVALID"


class CvParseFailed(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(alias="taskId", min_length=1)
    cv_id: str = Field(alias="cvId", min_length=1)
    reason: ParseFailureReason
    message: str = ""


from app.schemas.extracted_data import ExtractedCvData
CvParsed.model_rebuild()
