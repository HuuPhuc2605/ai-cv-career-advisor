"""Side-effect-free result preparation; durable store owns commit/publish."""
import asyncio
import httpx
from botocore.exceptions import BotoCoreError, ClientError

from app.services.llm_client import LlmResponseError, LlmTimeoutError
from app.core.timing import timed_step
from app.storage.object_storage_client import FileSourceError, FileSizeError
from app.storage.supabase_storage_client import StorageError


class ProcessingFailure(Exception):
    def __init__(self, reason: str, retryable: bool = False, http_status: int | None = None) -> None:
        self.reason = reason
        self.retryable = retryable
        self.http_status = http_status
        self.quota_limit = None
        super().__init__(reason)


def process_document(pipeline, event, max_text_chars: int,
                     storage_timeout_seconds: float = 5.0) -> dict:
    try:
        with timed_step("DOWNLOAD", event.task_id, event.attempt):
            async def download_with_deadline():
                return await asyncio.wait_for(
                    pipeline.storage.download(event.file_url),
                    timeout=storage_timeout_seconds,
                )
            content = asyncio.run(download_with_deadline())
    except FileSourceError:
        raise ProcessingFailure("FILE_SOURCE_FORBIDDEN") from None
    except FileSizeError:
        raise ProcessingFailure("CV_FILE_TOO_LARGE") from None
    except StorageError as exc:
        raise ProcessingFailure("FILE_DOWNLOAD_FAILED", exc.status == 429 or exc.status >= 500) from None
    except (BotoCoreError, ClientError, httpx.HTTPError, ConnectionError, TimeoutError,
            asyncio.TimeoutError):
        raise ProcessingFailure("FILE_DOWNLOAD_FAILED", True) from None
    with timed_step("FILE_VALIDATION", event.task_id, event.attempt):
        validation = pipeline.file_validator.validate(content, event.file_type)
    if not validation.ok:
        raise ProcessingFailure(validation.reason)
    try:
        with timed_step("TEXT_EXTRACTION", event.task_id, event.attempt):
            segments = pipeline.text_extractor.extract_segments(content, event.file_type)
    except Exception:
        raise ProcessingFailure("TEXT_EXTRACTION_FAILED") from None
    # Compact-citation extraction consumes segments directly. Avoid building a
    # second full-document string for the common CV/JD path; this matters for
    # large PDFs because the prompt is built from segments immediately after.
    segment_texts = [str(segment["text"]) for segment in segments]
    # Account for the separators that the legacy joined representation used,
    # while avoiding allocation of that representation on the compact path.
    text_length = sum(len(value) for value in segment_texts) + max(0, len(segment_texts) - 1)
    text = "" if getattr(pipeline.llm_client, "compact_citations", False) else "\n".join(segment_texts)
    if text_length == 0 or not any(value.strip() for value in segment_texts):
        raise ProcessingFailure("DOCUMENT_TEXT_EMPTY")
    if text_length > max_text_chars:
        raise ProcessingFailure("FILE_INVALID")
    try:
        with timed_step("LLM", event.task_id, event.attempt):
            result = asyncio.run(pipeline.llm_client.extract_structured_data(
                text, event.document_type, segments))
    except LlmTimeoutError:
        raise ProcessingFailure("LLM_TIMEOUT", True) from None
    except LlmResponseError:
        raise ProcessingFailure("LLM_RESPONSE_INVALID") from None
    except httpx.HTTPStatusError as exc:
        failure = ProcessingFailure("LLM_UNAVAILABLE", exc.response.status_code == 429
                                    or exc.response.status_code >= 500,
                                    http_status=exc.response.status_code)
        if exc.response.status_code == 404:
            failure.reason = "LLM_MODEL_UNAVAILABLE"
            failure.args = (failure.reason,)
        if exc.response.status_code == 429:
            # Only public quota identifiers, never provider messages/project IDs.
            try:
                details = exc.response.json().get("error", {}).get("details", [])
                identifiers = [v.get("quotaId") for d in details if isinstance(d, dict)
                               for v in d.get("violations", []) if isinstance(v, dict)]
                failure.quota_limit = next((name for name in identifiers if isinstance(name, str)
                    and name.startswith("Generate") and name.replace("-", "").isalnum()), None)
                if failure.quota_limit and "PerDay" in failure.quota_limit:
                    failure.reason = "LLM_QUOTA_EXHAUSTED"
                    failure.args = (failure.reason,)
                    failure.retryable = False
            except (ValueError, TypeError, AttributeError):
                pass
        raise failure from None
    except (httpx.RequestError, ConnectionError, TimeoutError):
        raise ProcessingFailure("LLM_UNAVAILABLE", True) from None
    with timed_step("SKILL_NORMALIZATION", event.task_id, event.attempt):
        result.skills = pipeline.skill_normalizer.normalize(result.skills)
    return result.model_dump(mode="json", by_alias=True)
