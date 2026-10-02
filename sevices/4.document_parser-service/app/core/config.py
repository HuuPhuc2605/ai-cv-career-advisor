from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "document-parser-service"
    host: str = "0.0.0.0"
    port: int = 8001

    database_url: str | None = None
    rabbitmq_url: str | None = None
    redis_url: str | None = None
    rabbitmq_exchange: str = "workflow-exchange"
    rabbitmq_request_queue: str = "document-parser.requests"
    rabbitmq_request_routing_key: str = "cv.parse.requested"

    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str | None = None
    s3_region: str = "us-east-1"

    llm_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_AI_API_KEY", "LLM_API_KEY"),
    )
    llm_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("GOOGLE_AI_MODEL", "LLM_MODEL"),
    )
    llm_endpoint: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta",
        validation_alias=AliasChoices("GOOGLE_AI_ENDPOINT", "LLM_ENDPOINT"),
    )
    llm_timeout_seconds: float = 30.0
    max_file_size_mb: int = Field(default=10, ge=1)
    celery_task_max_retries: int = Field(default=3, ge=0)

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
