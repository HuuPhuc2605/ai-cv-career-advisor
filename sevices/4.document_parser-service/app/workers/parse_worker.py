import logging
from celery import Celery
from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
celery_app = Celery("document_parser", broker=settings.rabbitmq_url)
celery_app.conf.update(task_serializer="json", accept_content=["json"],
    result_serializer="json", task_ignore_result=True, task_acks_late=True,
    control_queue_exclusive=True,
    event_queue_exclusive=True,
    task_default_queue=settings.celery_task_queue,
    task_reject_on_worker_lost=True, worker_prefetch_multiplier=1,
    task_soft_time_limit=settings.job_lease_seconds - 30,
    task_time_limit=settings.job_lease_seconds - 10)


@celery_app.task(name="document_parser.process_job")
def process_job(job_id: str) -> None:
    from app.runtime import get_job_store
    from app.runtime import build_pipeline
    from app.schemas.events import CvParseRequested
    from app.services.document_processor import process_document, ProcessingFailure
    store = get_job_store()
    store.check_schema()
    job = store.claim(job_id, settings.job_lease_seconds)
    if not job:
        return
    event = CvParseRequested.model_validate(job["request"])
    payload = {"taskId": event.task_id, "cvId": event.cv_id}
    try:
        result = process_document(build_pipeline(), event, settings.max_text_chars)
        store.finish(job, {**payload, "extractedData": result}, "cv.parsed", save_analysis=True)
    except ProcessingFailure as exc:
        if exc.retryable and job["failures"] < settings.celery_task_max_retries:
            store.retry_later(job, min(60, 5 * 2 ** job["failures"]))
        else:
            store.finish(job, {**payload, "reason": exc.reason,
                               "message": "Document processing failed"}, "cv.parse.failed")
    except Exception as exc:
        # Keep the lease for recovery. Never log provider exceptions/URLs/secrets.
        logger.error("jobId=%s failureType=%s", job_id, type(exc).__name__)
        if job["failures"] < settings.celery_task_max_retries:
            store.retry_later(job, 10)
        else:
            store.finish(job, {**payload, "reason": "PROCESSING_ERROR",
                               "message": "Document processing failed"}, "cv.parse.failed")


@celery_app.task(name="document_parser.process_cv")
def process_cv(task_id: str, cv_id: str, file_url: str, file_type: str) -> None:
    """Compatibility adapter: still validates ownership and persists the job."""
    from app.schemas.events import CvParseRequested
    from app.services.coordinator import accept_request
    event = CvParseRequested(taskId=task_id, cvId=cv_id, fileUrl=file_url, fileType=file_type)
    process_job.delay(accept_request(event))
