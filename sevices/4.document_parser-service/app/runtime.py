from app.core.config import get_settings
from app.core.database import get_session_factory
from app.pipeline import ParsePipeline
from app.publishers.parse_result_publisher import ParseResultPublisher
from app.repositories.ports import StatusRepository
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyParserRepository,
    SqlAlchemySkillCatalogRepository,
)
from app.services.document_normalizer import DocumentNormalizer
from app.services.file_validator import FileValidator
from app.services.http_llm_provider import HttpLlmProvider
from app.services.llm_client import LlmClient
from app.services.text_extractor import TextExtractor
from app.storage.object_storage_client import ObjectStorageClient


def build_pipeline() -> ParsePipeline:
    settings = get_settings()
    required = {
        "DATABASE_URL": settings.database_url,
        "RABBITMQ_URL": settings.rabbitmq_url,
        "S3_BUCKET": settings.s3_bucket,
        "GOOGLE_AI_API_KEY": settings.llm_api_key,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing required document parser settings: " + ", ".join(missing)
        )

    session_factory = get_session_factory()
    storage = ObjectStorageClient(
        bucket=settings.s3_bucket,
        endpoint=settings.s3_endpoint,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
        region=settings.s3_region,
    )
    llm_provider = HttpLlmProvider(
        endpoint=settings.llm_endpoint,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
    return ParsePipeline(
        file_validator=FileValidator(settings.max_file_size_bytes),
        storage=storage,
        text_extractor=TextExtractor(),
        document_normalizer=DocumentNormalizer(),
        llm_client=LlmClient(
            llm_provider.generate_content,
            timeout_seconds=settings.llm_timeout_seconds,
        ),
        skill_catalog=SqlAlchemySkillCatalogRepository(session_factory),
        repository=SqlAlchemyParserRepository(session_factory),
        publisher=ParseResultPublisher(
            settings.rabbitmq_url,
            settings.rabbitmq_exchange,
        ),
    )


def get_status_repository() -> StatusRepository:
    return SqlAlchemyParserRepository(get_session_factory())
