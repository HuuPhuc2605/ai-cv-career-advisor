from app.core.config import get_settings
from functools import lru_cache
from app.pipeline import ParsePipeline
from app.publishers.parse_result_publisher import ParseResultPublisher
from app.repositories.ports import StatusRepository
from app.repositories.supabase_repositories import (
    SupabaseParserRepository, SupabaseSkillCatalogRepository, SupabaseJobStore,
)
from app.services.document_normalizer import DocumentNormalizer
from app.services.file_validator import FileValidator
from app.services.http_llm_provider import HttpLlmProvider
from app.services.llm_client import LlmClient
from app.services.text_extractor import TextExtractor
from app.storage.object_storage_client import ObjectStorageClient
from app.storage.supabase_storage_client import SupabaseStorageClient


@lru_cache(maxsize=1)
def build_storage() -> SupabaseStorageClient | ObjectStorageClient:
    settings = get_settings()
    if settings.storage_provider == "supabase":
        return SupabaseStorageClient(settings.supabase_url or "",
            settings.supabase_secret_key or "", settings.supabase_storage_bucket,
            settings.max_file_size_bytes, settings.storage_timeout_seconds,
            legacy_storage=build_legacy_storage if settings.s3_bucket else None)
    return build_legacy_storage()


@lru_cache(maxsize=1)
def build_legacy_storage() -> ObjectStorageClient:
    settings = get_settings()
    if not settings.s3_bucket:
        raise RuntimeError("S3_BUCKET is required")
    return ObjectStorageClient(bucket=settings.s3_bucket, endpoint=settings.s3_endpoint,
        access_key=settings.s3_access_key, secret_key=settings.s3_secret_key,
        region=settings.s3_region, max_bytes=settings.max_file_size_bytes,
        allowed_buckets=settings.allowed_s3_buckets)


def build_pipeline() -> ParsePipeline:
    settings = get_settings()
    required = {
        "SUPABASE_URL": settings.supabase_url,
        "SUPABASE_SECRET_KEY": settings.supabase_secret_key,
        "RABBITMQ_URL": settings.rabbitmq_url,
        "GOOGLE_AI_API_KEY": settings.llm_api_key,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing required document parser settings: " + ", ".join(missing)
        )

    storage = build_storage()
    llm_provider = HttpLlmProvider(
        endpoint=settings.llm_endpoint,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        thinking_budget=settings.llm_thinking_budget,
        compact_citations=settings.llm_compact_citations,
    )
    return ParsePipeline(
        file_validator=FileValidator(settings.max_file_size_bytes),
        storage=storage,
        text_extractor=TextExtractor(),
        document_normalizer=DocumentNormalizer(),
        llm_client=LlmClient(
            llm_provider.generate_content,
            timeout_seconds=settings.llm_timeout_seconds,
            compact_citations=settings.llm_compact_citations,
            generate_document=llm_provider.generate_document,
        ),
        skill_catalog=SupabaseSkillCatalogRepository(),
        skill_batch_lookup=settings.skill_batch_lookup,
        repository=SupabaseParserRepository(),
        publisher=ParseResultPublisher(
            settings.rabbitmq_url,
            settings.rabbitmq_exchange,
        ),
    )


def get_status_repository() -> StatusRepository:
    return SupabaseParserRepository()


def get_job_store() -> SupabaseJobStore:
    return SupabaseJobStore()
