"""Side-effect-free result preparation; durable store owns commit/publish."""
import asyncio
import httpx
from botocore.exceptions import BotoCoreError, ClientError

from app.services.llm_client import LlmResponseError, LlmTimeoutError
from app.storage.object_storage_client import FileSourceError, FileSizeError


class ProcessingFailure(Exception):
    def __init__(self, reason: str, retryable: bool = False) -> None:
        self.reason = reason
        self.retryable = retryable
        super().__init__(reason)


def process_document(pipeline, event, max_text_chars: int) -> dict:
    try:
        content = asyncio.run(pipeline.storage.download(event.file_url))
    except FileSourceError:
        raise ProcessingFailure("FILE_SOURCE_FORBIDDEN") from None
    except FileSizeError:
        raise ProcessingFailure("CV_FILE_TOO_LARGE") from None
    except (BotoCoreError, ClientError, httpx.HTTPError, ConnectionError, TimeoutError):
        raise ProcessingFailure("FILE_DOWNLOAD_FAILED", True) from None
    validation = pipeline.file_validator.validate(content, event.file_type)
    if not validation.ok:
        raise ProcessingFailure(validation.reason)
    try:
        segments = pipeline.text_extractor.extract_segments(content, event.file_type)
    except Exception:
        raise ProcessingFailure("TEXT_EXTRACTION_FAILED") from None
    text = "\n".join(str(segment["text"]) for segment in segments)
    if not text.strip():
        raise ProcessingFailure("DOCUMENT_TEXT_EMPTY")
    if len(text) > max_text_chars:
        raise ProcessingFailure("FILE_INVALID")
    try:
        result = asyncio.run(pipeline.llm_client.extract_structured_data(
            text, event.document_type, segments))
    except LlmTimeoutError:
        raise ProcessingFailure("LLM_TIMEOUT", True) from None
    except LlmResponseError:
        raise ProcessingFailure("LLM_RESPONSE_INVALID") from None
    except httpx.HTTPStatusError as exc:
        raise ProcessingFailure("LLM_UNAVAILABLE", exc.response.status_code == 429
                                or exc.response.status_code >= 500) from None
    except (httpx.RequestError, ConnectionError, TimeoutError):
        raise ProcessingFailure("LLM_UNAVAILABLE", True) from None
    result.skills = pipeline.skill_normalizer.normalize(result.skills)
    return result.model_dump(mode="json", by_alias=True)
