import logging

from celery import Celery

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
celery_app = Celery("document_parser", broker=settings.rabbitmq_url, backend=settings.redis_url)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json")


@celery_app.task(bind=True, max_retries=3, name="document_parser.process_cv")
def process_cv(self, task_id: str, cv_id: str, file_url: str, file_type: str) -> None:
    """Dispatch the pipeline in a worker process.

    Concrete repository/provider wiring is intentionally supplied by the runtime
    composition layer after the shared database schema is confirmed.
    """
    from app.runtime import build_pipeline

    try:
        build_pipeline().process(task_id, cv_id, file_url, file_type)
    except (ConnectionError, TimeoutError) as exc:
        logger.exception("Transient pipeline dependency failure taskId=%s cvId=%s", task_id, cv_id)
        raise self.retry(exc=exc, countdown=5 * (2 ** self.request.retries)) from exc
