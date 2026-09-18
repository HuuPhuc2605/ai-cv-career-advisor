from app.core.config import get_settings
from app.core.database import get_session_factory
from app.pipeline import ParsePipeline
from app.repositories.ports import StatusRepository
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyParserRepository,
    SqlAlchemySkillCatalogRepository,
)


def build_pipeline() -> ParsePipeline:
    raise RuntimeError(
        "Database repository and LLM provider wiring require the confirmed shared schema "
        "and runtime configuration"
    )


def get_status_repository() -> StatusRepository:
    return SqlAlchemyParserRepository(get_session_factory())
