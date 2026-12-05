import asyncio
import logging
import time
from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Protocol

from app.repositories.ports import ParserRepository, SkillCatalogRepository
from app.schemas.events import CvParseFailed, CvParsed
from app.schemas.extracted_data import ExtractedCvData
from app.services.document_normalizer import DocumentNormalizer
from app.services.file_validator import FileValidator
from app.services.llm_client import LlmClient, LlmResponseError, LlmTimeoutError
from app.services.skill_normalizer import SkillNormalizer
from app.services.text_extractor import TextExtractor

logger = logging.getLogger(__name__)


class FileStorage(Protocol):
    async def download(self, file_url: str) -> bytes: ...

    def upload(self, content: bytes, object_key: str, content_type: str) -> str: ...


class ResultPublisher(Protocol):
    def publish_parsed(self, event: CvParsed) -> None: ...

    def publish_failed(self, event: CvParseFailed) -> None: ...


class ParsePipeline:
    def __init__(
        self,
        file_validator: FileValidator,
        storage: FileStorage,
        text_extractor: TextExtractor,
        document_normalizer: DocumentNormalizer,
        llm_client: LlmClient,
        skill_catalog: SkillCatalogRepository,
        repository: ParserRepository,
        publisher: ResultPublisher,
        skill_batch_lookup: bool = False,
    ) -> None:
        self.file_validator = file_validator
        self.storage = storage
        self.text_extractor = text_extractor
        self.document_normalizer = document_normalizer
        self.llm_client = llm_client
        self.skill_normalizer = SkillNormalizer(skill_catalog.find_canonical,
            getattr(skill_catalog, "find_many", None) if skill_batch_lookup else None)
        self.repository = repository
        self.publisher = publisher

    def process(self, task_id: str, cv_id: str, file_url: str, file_type: str) -> None:
        started = time.monotonic()
        logger.info("taskId=%s cvId=%s step=DOWNLOAD status=STARTED", task_id, cv_id)
        content = asyncio.run(self.storage.download(file_url))
        validation = self.file_validator.validate(content, file_type)
        if not validation.ok:
            self.publisher.publish_failed(
                CvParseFailed(
                    taskId=task_id,
                    cvId=cv_id,
                    reason=validation.reason or "CV_FILE_TYPE_NOT_SUPPORTED",
                    message=self._failure_message(validation.reason),
                )
            )
            return

        file_hash = self.file_validator.checksum(content)
        existing = self.repository.find_completed_by_hash(file_hash)
        if existing:
            extracted_data = ExtractedCvData.model_validate(existing["extracted_data"])
            self.repository.save_extracted_data(task_id, cv_id, extracted_data.model_dump(mode="json"))
            self.publisher.publish_parsed(
                CvParsed(taskId=task_id, cvId=cv_id, extractedData=extracted_data)
            )
            return

        object_key = f"cvs/{cv_id}/{file_hash}.{file_type.lower()}"
        storage_url = self.storage.upload(
            content, object_key, self._content_type(file_type)
        )
        self.repository.update_cv_file_metadata(cv_id, storage_url, file_hash)

        plain_text = self.text_extractor.extract(content, file_type)
        normalized_text = self.document_normalizer.normalize(plain_text)
        try:
            extracted_data = asyncio.run(
                self.llm_client.extract_structured_data(normalized_text)
            )
        except LlmTimeoutError:
            self.publisher.publish_failed(
                CvParseFailed(
                    taskId=task_id,
                    cvId=cv_id,
                    reason="LLM_TIMEOUT",
                    message="LLM request timed out after 30 seconds",
                )
            )
            return
        except LlmResponseError as exc:
            self.publisher.publish_failed(
                CvParseFailed(
                    taskId=task_id,
                    cvId=cv_id,
                    reason="LLM_RESPONSE_INVALID",
                    message=str(exc),
                )
            )
            return

        normalized_skills = self.skill_normalizer.normalize(extracted_data.skills)
        result = extracted_data.model_copy(update={"skills": normalized_skills})
        self.repository.save_extracted_data(
            task_id, cv_id, result.model_dump(mode="json")
        )
        self.publisher.publish_parsed(
            CvParsed(taskId=task_id, cvId=cv_id, extractedData=result)
        )
        logger.info(
            "taskId=%s cvId=%s step=PIPELINE status=SUCCESS duration=%.3f",
            task_id,
            cv_id,
            time.monotonic() - started,
        )

    @staticmethod
    def _content_type(file_type: str) -> str:
        return {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }[file_type.lower()]

    @staticmethod
    def _failure_message(reason: str | None) -> str:
        return {
            "CV_FILE_TYPE_NOT_SUPPORTED": "Only PDF and DOCX files are supported",
            "CV_FILE_TOO_LARGE": "CV file exceeds the 10 MB limit",
        }.get(reason, "CV file validation failed")
