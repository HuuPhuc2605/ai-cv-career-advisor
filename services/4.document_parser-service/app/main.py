import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response

from app.api.internal_router import router as internal_router
from app.api.documents_router import router as documents_router
from app.api.history_router import router as history_router
from app.api.admin_router import router as admin_router
from app.consumers.parse_request_consumer import consume_parse_requests, recover_jobs
from app.consumers.deletion_consumer import consume_deletions
from app.core.config import get_settings
from app.core.background import supervise
from app.core.correlation import correlation_middleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    app_logger = logging.getLogger("app")
    if not app_logger.handlers:
        app_logger.addHandler(logging.StreamHandler())
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = get_settings()
    if not settings.rabbitmq_url:
        raise RuntimeError("RABBITMQ_URL must be configured")

    consumer_task = asyncio.create_task(supervise(lambda: consume_parse_requests(settings), "parse-consumer"))
    app.state.consumer_task = consumer_task
    recovery_task = asyncio.create_task(recover_jobs(settings))
    app.state.recovery_task = recovery_task
    deletion_task = asyncio.create_task(supervise(lambda: consume_deletions(settings), "deletion-consumer"))
    app.state.deletion_task = deletion_task
    try:
        yield
    finally:
        consumer_task.cancel()
        recovery_task.cancel()
        deletion_task.cancel()
        await asyncio.gather(consumer_task, recovery_task, deletion_task, return_exceptions=True)


app = FastAPI(
    title="Document Parser Service",
    version="0.1.0",
    lifespan=lifespan,
)
app.middleware("http")(correlation_middleware)


@app.middleware("http")
async def request_timing(request: Request, call_next) -> Response:
    """Emit safe route timing so parser polling and worker time are separable."""
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        logging.getLogger("app.http").info(
            "request_timing route=%s method=%s status=%s duration_ms=%.2f",
            path,
            request.method,
            status,
            (time.perf_counter() - started) * 1000,
        )
app.include_router(internal_router)
app.include_router(history_router)
app.include_router(documents_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready() -> dict[str, str]:
    from app.runtime import get_job_store
    tasks = [getattr(app.state, name, None) for name in ("consumer_task", "recovery_task", "deletion_task")]
    if any(task is None or task.done() for task in tasks):
        raise HTTPException(503, "Background processing unavailable")
    try:
        await asyncio.to_thread(get_job_store().check_schema)
        from app.services.document_upload import UploadRepository
        await asyncio.to_thread(UploadRepository().check_schema)
        from app.consumers import parse_request_consumer
        connection = parse_request_consumer.broker_connection
        if not connection or not connection.connected.is_set():
            raise RuntimeError("Broker disconnected")
        from app.workers.parse_worker import celery_app
        from app.core.worker_health import check_parser_workers
        settings = get_settings()
        if not settings.llm_api_key:
            raise RuntimeError("Processing dependencies not configured")
        from app.runtime import build_storage
        storage = await asyncio.to_thread(build_storage)
        if settings.storage_provider == "supabase":
            await asyncio.to_thread(storage.check_ready)
        await asyncio.to_thread(check_parser_workers, celery_app,
                                settings.celery_task_queue, settings.worker_inspection_timeout_seconds)
    except Exception as error:
        # Provider exception bodies may contain personal data; log safe codes only.
        logging.getLogger(__name__).warning(
            'Parser readiness failed: type=%s code=%s',
            type(error).__name__, getattr(error, 'code', ''))
        raise HTTPException(503, "Parser dependencies unavailable") from None
    return {"status": "ready"}
