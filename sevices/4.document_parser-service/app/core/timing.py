"""Privacy-safe workflow stage timing; never log document or provider content."""
from contextlib import contextmanager
from contextvars import ContextVar
import logging
import time

logger = logging.getLogger(__name__)
current_task_id: ContextVar[str] = ContextVar("parser_task_id", default="standalone")


@contextmanager
def timed_step(step: str, task_id: str, attempt: int = 0):
    started = time.monotonic()
    started_ms = int(time.time() * 1000)
    status = "SUCCESS"
    token = current_task_id.set(task_id)
    try:
        yield
    except BaseException:
        status = "FAILED"
        raise
    finally:
        duration_ms = (time.monotonic() - started) * 1000
        logger.info("stage_timing service=document-parser workflow_id=%s job_id=%s attempt=%d stage=%s status=%s duration_ms=%.2f",
                    task_id, task_id, attempt, step, status, duration_ms)
        logger.info("flow_timing workflow_id=%s stage=%s start_ms=%s end_ms=%s duration_ms=%.2f status=%s",
                    task_id, step, started_ms, int(time.time() * 1000), duration_ms, status)
        current_task_id.reset(token)
