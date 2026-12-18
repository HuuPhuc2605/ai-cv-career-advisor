"""Validated Supabase/E5 settings; legacy SQL tests are separate."""
from functools import lru_cache
from urllib.parse import quote, urlparse
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    supabase_url: str
    supabase_secret_key: str = Field(repr=False)
    jwt_audience: str = "authenticated"
    rabbitmq_url: str | None = Field(default=None, repr=False)
    spring_rabbitmq_host: str | None = None
    spring_rabbitmq_port: int = Field(default=5671, ge=1, le=65535)
    spring_rabbitmq_username: str | None = None
    spring_rabbitmq_password: str | None = Field(default=None, repr=False)
    spring_rabbitmq_ssl_enabled: bool = True
    spring_rabbitmq_virtual_host: str = "/"
    matcher_exchange: str = "career_matching"
    model_path: str = "../../.local/models/multilingual-e5-small"
    model_cpu_threads: int = Field(default=2, ge=1, le=16)
    matcher_inference_concurrency: int = Field(default=2, ge=1, le=8)
    jd_use_v31: bool = True
    jd_related_threshold: float = Field(default=.82, ge=0, le=1)
    # Retrieved line must beat the CV's next-best line by this cosine margin (calibrated, see
    # docs/benchmark-plan.md); 0 disables it.
    jd_related_margin: float = Field(default=.02, ge=0, le=1)
    recovery_interval_seconds: float = Field(default=3, ge=1, le=60)

    @model_validator(mode="after")
    def validate_runtime(self):
        url = urlparse(self.supabase_url)
        if (url.scheme != "https" or not url.hostname or url.username or url.query
                or url.fragment or url.path not in ("", "/")):
            raise ValueError("SUPABASE_URL must be an HTTPS origin")
        if not self.supabase_secret_key.startswith(("sb_secret_", "eyJ")):
            raise ValueError("Supabase backend secret required")
        if not self.rabbitmq_url and self.spring_rabbitmq_host:
            if not self.spring_rabbitmq_username or not self.spring_rabbitmq_password:
                raise ValueError("RabbitMQ credentials required")
            host = self.spring_rabbitmq_host
            if any(c in host for c in "/@?#"):
                raise ValueError("RabbitMQ hostname required")
            scheme = "amqps" if self.spring_rabbitmq_ssl_enabled else "amqp"
            self.rabbitmq_url = (f"{scheme}://{quote(self.spring_rabbitmq_username, safe='')}:"
                f"{quote(self.spring_rabbitmq_password, safe='')}@{host}:{self.spring_rabbitmq_port}/"
                f"{quote(self.spring_rabbitmq_virtual_host, safe='')}")
        if not self.rabbitmq_url:
            raise ValueError("RabbitMQ configuration required")
        broker = urlparse(self.rabbitmq_url)
        if broker.scheme not in ("amqp", "amqps") or not broker.hostname or broker.query or broker.fragment:
            raise ValueError("AMQP broker URL required")
        return self


@lru_cache
def get_runtime_settings() -> RuntimeSettings:
    return RuntimeSettings()
