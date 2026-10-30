import logging
import time
from datetime import datetime, timezone
from celery import Celery
from celery.signals import worker_ready
from app.core.timing import timed_step
from app.core.config import get_settings

logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
settings = get_settings()
celery_app = Celery("document_parser", broker=settings.rabbitmq_url)
_soft_limit = min(settings.job_lease_seconds - 30, 20)
_hard_limit = min(settings.job_lease_seconds - 10, 30)
celery_app.conf.update(task_serializer="json", accept_content=["json"],
    broker_transport_options={"confirm_publish": True},
    broker_heartbeat=30,
    broker_connection_retry_on_startup=True,
    result_serializer="json", task_ignore_result=True, task_acks_late=True,
    control_queue_exclusive=True,
    event_queue_exclusive=True,
    task_default_queue=settings.celery_task_queue,
    task_reject_on_worker_lost=True, worker_prefetch_multiplier=1,
    # A broken provider must not keep a leased job running for minutes.
    # Storage/LLM have stricter per-stage deadlines; these are the final fence.
    task_soft_time_limit=_soft_limit,
    task_time_limit=_hard_limit)


@worker_ready.connect
def warm_parser_metadata(**kwargs) -> None:
    """Move shared metadata/SDK initialization out of the first user's parse."""
    started = time.monotonic()
    try:
        from app.runtime import build_storage, get_job_store
        from app.repositories.supabase_repositories import SupabaseSkillCatalogRepository
        build_storage()
        get_job_store().check_schema()
        SupabaseSkillCatalogRepository().find_many(["python"])
        logger.info("step=WORKER_WARMUP status=SUCCESS duration=%.3f", time.monotonic()-started)
    except Exception as exc:
        logger.warning("step=WORKER_WARMUP status=FAILED failureType=%s", type(exc).__name__)


@celery_app.task(name="document_parser.process_job")
def process_job(job_id: str) -> None:
    from app.runtime import get_job_store
    from app.runtime import build_pipeline
    from app.schemas.events import CvParseRequested
    from app.services.document_processor import process_document, ProcessingFailure
    store = get_job_store()
    with timed_step("SCHEMA", job_id):
        store.check_schema()
    with timed_step("CLAIM", job_id):
        job = store.claim(job_id, settings.job_lease_seconds)
    if not job:
        logger.debug("jobId=%s step=CLAIM status=SKIPPED", job_id)
        return
    event = CvParseRequested.model_validate(job["request"])
    started = time.monotonic()
    created = job.get("created_at")
    if isinstance(created, str):
        try:
            accepted = datetime.fromisoformat(created.replace("Z", "+00:00"))
            if accepted.tzinfo is not None:
                # Local and database wall clocks can differ; this is not queue latency.
                logger.info("taskId=%s step=JOB_AGE attempt=%d failures=%d clockVerified=False seconds=%.3f",
                            event.task_id, event.attempt, job["failures"],
                            (datetime.now(timezone.utc) - accepted).total_seconds())
        except ValueError:
            pass
    payload = {"taskId": event.task_id, "cvId": event.cv_id}
    try:
        result = process_document(build_pipeline(), event, settings.max_text_chars,
                                   settings.storage_timeout_seconds)
        with timed_step("COMMIT", event.task_id, event.attempt):
            committed = store.finish(job, {**payload, "extractedData": result}, "cv.parsed", save_analysis=True)
        logger.info("taskId=%s step=RESULT committed=%s", event.task_id, committed)
        logger.info("workflow_result service=document-parser workflow_id=%s outcome=%s",
                    event.task_id, "success" if committed else "failed")
        if committed and settings.upload_cache_directory:
            try:
                from app.runtime import build_storage
                build_storage().cache.discard(event.file_url)
            except Exception as exc:
                logger.warning("step=UPLOAD_CACHE_CLEANUP failureType=%s", type(exc).__name__)
    except ProcessingFailure as exc:
        logger.info("workflow_result service=document-parser workflow_id=%s outcome=failed", event.task_id)
        logger.warning("jobId=%s taskId=%s reason=%s httpStatus=%s quotaLimit=%s retryable=%s failures=%d",
                       job_id, event.task_id, exc.reason, exc.http_status, exc.quota_limit,
                       exc.retryable, job["failures"])
        if exc.retryable and job["failures"] < settings.celery_task_max_retries:
            delay = min(60, 5 * 2 ** job["failures"])
            if store.retry_later(job, delay):
                process_job.apply_async(args=[job_id], countdown=delay, task_id=job_id)
        else:
            store.finish(job, {**payload, "reason": exc.reason,
                               "message": "Document processing failed"}, "cv.parse.failed")
    except Exception as exc:
        # Keep the lease for recovery. Never log provider exceptions/URLs/secrets.
        logger.info("workflow_result service=document-parser workflow_id=%s outcome=failed", event.task_id)
        logger.error("jobId=%s failureType=%s", job_id, type(exc).__name__)
        if job["failures"] < settings.celery_task_max_retries:
            if store.retry_later(job, 10):
                process_job.apply_async(args=[job_id], countdown=10, task_id=job_id)
        else:
            store.finish(job, {**payload, "reason": "PROCESSING_ERROR",
                               "message": "Document processing failed"}, "cv.parse.failed")
    finally:
        logger.info("taskId=%s attempt=%d failures=%d step=WORKER duration=%.3f",
                    event.task_id, event.attempt, job["failures"], time.monotonic() - started)


@celery_app.task(name="document_parser.process_cv")
def process_cv(task_id: str, cv_id: str, file_url: str, file_type: str) -> None:
    """Compatibility adapter: still validates ownership and persists the job."""
    from app.schemas.events import CvParseRequested
    from app.services.coordinator import accept_request
    event = CvParseRequested(taskId=task_id, cvId=cv_id, fileUrl=file_url, fileType=file_type)
    process_job.delay(accept_request(event))
