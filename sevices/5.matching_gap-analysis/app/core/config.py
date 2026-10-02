from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration; research-dependent values remain unset until approved."""

    app_name: str = "matcher-gap-analysis"
    database_url: str | None = None
    rabbitmq_url: str | None = None
    rabbitmq_exchange: str = "career_matching"
    rabbitmq_queue: str = "matcher.match.requested"
    bert_model_name: str | None = None
    semantic_threshold: float = 0.75
    weight_exact: float = 0.6
    weight_semantic: float = 0.4
    top_n_careers: int = 5
    rabbitmq_retry_limit: int = 3
    rabbitmq_retry_queue: str = "matcher.match.requested.retry"
    rabbitmq_dead_letter_queue: str = "matcher.match.requested.dlq"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
