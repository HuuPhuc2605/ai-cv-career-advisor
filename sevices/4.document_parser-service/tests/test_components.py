import asyncio

import pytest

from app.schemas.events import CvParseRequested
from app.services.document_normalizer import DocumentNormalizer
from app.services.file_validator import FileValidator
from app.services.llm_client import LlmClient, LlmResponseError, LlmTimeoutError
from app.services.skill_normalizer import SkillNormalizer


def test_file_validator_accepts_pdf_and_hashes_content() -> None:
    validator = FileValidator(10)
    assert validator.validate(b"%PDF-1", "pdf").ok
    assert len(validator.checksum(b"pdf")) == 64


def test_file_validator_rejects_unsupported_and_large_files() -> None:
    validator = FileValidator(3)
    assert validator.validate(b"pdf", "txt").reason == "CV_FILE_TYPE_NOT_SUPPORTED"
    assert validator.validate(b"toolong", "pdf").reason == "CV_FILE_TOO_LARGE"


def test_document_normalizer_removes_empty_lines_and_extra_spaces() -> None:
    assert DocumentNormalizer().normalize("Java   Spring Boot\n\n MySQL") == (
        "Java Spring Boot\nMySQL"
    )


def test_skill_normalizer_resolves_aliases_and_deduplicates() -> None:
    normalizer = SkillNormalizer(lambda value: "Python" if value == "python" else None)
    assert normalizer.normalize(["ReactJS", "React.js", " python "]) == ["Python", "React"]


def test_requested_event_keeps_contract_field_names() -> None:
    event = CvParseRequested.model_validate(
        {"taskId": "t", "cvId": "c", "fileUrl": "u", "fileType": "docx"}
    )
    assert event.model_dump(by_alias=True, include={"task_id", "cv_id", "file_url", "file_type"}) == {
        "taskId": "t",
        "cvId": "c",
        "fileUrl": "u",
        "fileType": "docx",
    }


def test_requested_event_normalizes_persisted_uppercase_types() -> None:
    event = CvParseRequested.model_validate(
        {"taskId": "t", "cvId": "c", "fileUrl": "u", "fileType": "PDF", "documentType": "JD"}
    )
    assert event.file_type == "pdf"
    assert event.document_type == "jd"


@pytest.mark.asyncio
async def test_llm_client_validates_structured_response() -> None:
    async def generate(_: str) -> str:
        return '{"education": [], "experience": [], "skills": ["ReactJS"]}'

    result = await LlmClient(generate).extract_structured_data("cv")
    assert result.skills == ["ReactJS"]


@pytest.mark.asyncio
async def test_llm_client_rejects_invalid_response() -> None:
    async def generate(_: str) -> str:
        return "{}"

    with pytest.raises(LlmResponseError):
        await LlmClient(generate).extract_structured_data("cv")


@pytest.mark.asyncio
async def test_llm_client_maps_timeout() -> None:
    async def generate(_: str) -> str:
        await asyncio.sleep(0.02)
        return "{}"

    with pytest.raises(LlmTimeoutError):
        await LlmClient(generate, timeout_seconds=0.001).extract_structured_data("cv")
