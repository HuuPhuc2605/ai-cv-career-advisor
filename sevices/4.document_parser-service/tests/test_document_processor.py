from types import SimpleNamespace
import json
import pytest
from app.services.document_processor import process_document, ProcessingFailure
from app.services.llm_client import LlmClient, LlmResponseError
from app.services.file_validator import FileValidator
from app.services.skill_normalizer import SkillNormalizer
from app.schemas.events import CvParseRequested


def event():
    return CvParseRequested(taskId="t", cvId="c", fileUrl="s3://b/k", fileType="pdf")


def pipeline(text="Python"):
    class Storage:
        async def download(self, _):
            return b"%PDF-1.7"
    class Extractor:
        def extract_segments(self, *args):
            return [{"sourceId": "page-1", "text": text, "location": {"page": 1}}]
    async def generate(_):
        return '{"education":[],"experience":[],"skills":["Python"],"evidence":[{"sourceId":"page-1","quote":"Python"}]}'
    return SimpleNamespace(storage=Storage(), text_extractor=Extractor(),
        file_validator=FileValidator(100), llm_client=LlmClient(generate),
        skill_normalizer=SkillNormalizer(lambda _: None))


def test_success_keeps_sources_and_unknown_skill():
    data = process_document(pipeline(), event(), 1000)
    assert data["skills"] == ["Python"]
    assert data["sourceSegments"][0]["location"] == {"page": 1}
    assert data["evidence"][0]["quote"] == "Python"


def test_image_pdf_never_calls_llm():
    with pytest.raises(ProcessingFailure) as failure:
        process_document(pipeline(""), event(), 1000)
    assert failure.value.reason == "DOCUMENT_TEXT_EMPTY"


def test_text_limit_rejected():
    with pytest.raises(ProcessingFailure) as failure:
        process_document(pipeline("Python" * 50), event(), 5)
    assert failure.value.reason == "FILE_INVALID"


def test_storage_download_timeout_is_bounded():
    import asyncio

    p = pipeline()
    async def slow_download(_):
        await asyncio.sleep(1)
        return b"%PDF-1.7"
    p.storage.download = slow_download
    with pytest.raises(ProcessingFailure) as failure:
        process_document(p, event(), 1000, storage_timeout_seconds=0.001)
    assert failure.value.reason == "FILE_DOWNLOAD_FAILED"
    assert failure.value.retryable is True


@pytest.mark.asyncio
async def test_fabricated_evidence_rejected():
    async def generate(_):
        return '{"education":[],"experience":[],"skills":[],"evidence":[{"sourceId":"missing","quote":"made up"}]}'
    with pytest.raises(LlmResponseError):
        await LlmClient(generate).extract_structured_data("Python", "cv",
            [{"sourceId": "s", "text": "Python"}])


@pytest.mark.asyncio
async def test_skill_objects_are_rejected_without_silently_losing_skills():
    async def generate(_):
        return json.dumps({"education": [], "experience": [],
                           "skills": [{"name": "Python"}],
                           "evidence": [{"sourceId": "s", "quote": "Python"}]})
    with pytest.raises(LlmResponseError):
        await LlmClient(generate).extract_structured_data("Python", "cv",
            [{"sourceId": "s", "text": "Python"}])


@pytest.mark.asyncio
async def test_reformatted_evidence_remains_rejected():
    async def generate(_):
        return json.dumps({"education": [], "experience": [], "skills": ["Python"],
                           "evidence": [{"sourceId": "s", "quote": "Python FastAPI"}]})
    with pytest.raises(LlmResponseError):
        await LlmClient(generate).extract_structured_data("Python\nFastAPI", "cv",
            [{"sourceId": "s", "text": "Python\nFastAPI"}])


def test_provider_quota_status_is_observable_without_private_response():
    import httpx
    p = pipeline()
    async def unavailable(*args):
        request = httpx.Request("POST", "https://provider.example")
        response = httpx.Response(429, request=request, json={"error": {
            "message": "private provider body", "details": [{"violations": [
                {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}})
        raise httpx.HTTPStatusError("private", request=request, response=response)
    p.llm_client.extract_structured_data = unavailable
    with pytest.raises(ProcessingFailure) as failure:
        process_document(p, event(), 1000)
    assert failure.value.http_status == 429
    assert failure.value.quota_limit == "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
    assert failure.value.reason == "LLM_QUOTA_EXHAUSTED"
    assert not failure.value.retryable
    assert "private" not in str(failure.value)


def test_missing_model_is_permanent_and_does_not_expose_provider_body():
    import httpx
    p = pipeline()
    async def unavailable(*args):
        request = httpx.Request("POST", "https://provider.example")
        response = httpx.Response(404, request=request, json={"error": {"message": "private"}})
        raise httpx.HTTPStatusError("private", request=request, response=response)
    p.llm_client.extract_structured_data = unavailable
    with pytest.raises(ProcessingFailure) as failure:
        process_document(p, event(), 1000)
    assert failure.value.reason == "LLM_MODEL_UNAVAILABLE"
    assert failure.value.http_status == 404
    assert failure.value.retryable is False
    assert "private" not in str(failure.value)
