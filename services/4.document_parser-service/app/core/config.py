from functools import lru_cache
from urllib.parse import quote

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True,
                                     populate_by_name=True)

    service_name: str = "document-parser-service"
    host: str = "0.0.0.0"
    port: int = 8001

    database_url: str | None = Field(default=None, repr=False)
    rabbitmq_url: str | None = Field(default=None, repr=False)
    spring_rabbitmq_host: str | None = None
    spring_rabbitmq_port: int | None = Field(default=None, ge=1, le=65535)
    spring_rabbitmq_username: str | None = None
    spring_rabbitmq_password: str | None = Field(default=None, repr=False)
    spring_rabbitmq_ssl_enabled: bool = False
    spring_rabbitmq_virtual_host: str = "/"
    redis_url: str | None = Field(default=None, repr=False)
    rabbitmq_exchange: str = "document_parsing"
    rabbitmq_request_queue: str = "document-parser.requests"
    rabbitmq_request_routing_key: str = "cv.parse.requested"

    s3_endpoint: str | None = None
    s3_access_key: str | None = Field(default=None, repr=False)
    s3_secret_key: str | None = Field(default=None, repr=False)
    s3_bucket: str | None = None
    s3_region: str = "us-east-1"
    storage_provider: str = Field(default="supabase", pattern="^(supabase|s3)$")
    supabase_storage_bucket: str = "parser-documents"
    storage_timeout_seconds: float = Field(default=5, ge=1, le=5)
    upload_cache_directory: str | None = None
    upload_cache_max_mb: int = Field(default=64, ge=10, le=256)
    upload_cache_ttl_seconds: int = Field(default=120, ge=10, le=600)

    llm_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_AI_API_KEY", "LLM_API_KEY"),
        repr=False,
    )
    llm_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias=AliasChoices("GOOGLE_AI_MODEL", "LLM_MODEL"),
    )
    llm_fallback_model: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_AI_FALLBACK_MODEL", "LLM_FALLBACK_MODEL"),
    )
    llm_endpoint: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta",
        validation_alias=AliasChoices("GOOGLE_AI_ENDPOINT", "LLM_ENDPOINT"),
    )
    # Keep one provider attempt inside the product's 10-second read budget.
    llm_timeout_seconds: float = Field(default=8.0, ge=1, le=8)
    llm_thinking_budget: int | None = Field(default=None, ge=0, le=24576)
    llm_compact_citations: bool = True
    skill_batch_lookup: bool = True
    max_file_size_mb: int = Field(default=10, ge=1)
    celery_task_max_retries: int = Field(default=3, ge=0)
    internal_api_token: str | None = Field(default=None, repr=False)
    allowed_download_hosts: list[str] = []
    allowed_s3_buckets: list[str] = []
    job_lease_seconds: int = Field(default=300, ge=60, le=3600)
    recovery_interval_seconds: int = Field(default=10, ge=1)
    worker_inspection_timeout_seconds: float = Field(default=5, ge=1, le=30)
    celery_task_queue: str = "document-parser.jobs"
    max_text_chars: int = Field(default=100000, ge=1000)
    supabase_url: str | None = None
    supabase_secret_key: str | None = Field(default=None, repr=False)
    supabase_timeout_ms: int = Field(default=5000, ge=1000, le=5000)
    jwt_audience: str = "authenticated"

    @model_validator(mode="after")
    def resolve_broker_url(self):
        """Accept the same split broker settings as Workflow without editing secrets."""
        if not self.rabbitmq_url and self.spring_rabbitmq_host:
            if not self.spring_rabbitmq_username or not self.spring_rabbitmq_password:
                raise ValueError("RabbitMQ username and password are required")
            host = self.spring_rabbitmq_host
            if any(char in host for char in "/@?#"):
                raise ValueError("SPRING_RABBITMQ_HOST must be a hostname")
            if ":" in host and not host.startswith("["):
                host = "[" + host + "]"
            scheme = "amqps" if self.spring_rabbitmq_ssl_enabled else "amqp"
            port = self.spring_rabbitmq_port or (5671 if self.spring_rabbitmq_ssl_enabled else 5672)
            username = quote(self.spring_rabbitmq_username, safe="")
            password = quote(self.spring_rabbitmq_password, safe="")
            vhost = quote(self.spring_rabbitmq_virtual_host, safe="")
            self.rabbitmq_url = f"{scheme}://{username}:{password}@{host}:{port}/{vhost}"
        return self

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
