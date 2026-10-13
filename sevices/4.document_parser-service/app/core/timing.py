"""Duration-only operational logs; never log documents or provider errors."""
from contextlib import contextmanager
from contextvars import ContextVar
import logging
import time

logger = logging.getLogger(__name__)
current_task_id: ContextVar[str] = ContextVar("parser_task_id", default="standalone")


@contextmanager
def timed_step(step: str, task_id: str, attempt: int = 0):
    started = time.monotonic()
    status = "SUCCESS"
    token = current_task_id.set(task_id)
    try:
        yield
    except BaseException:
        status = "FAILED"
        raise
    finally:
        logger.info("taskId=%s attempt=%d step=%s status=%s duration=%.3f",
                    task_id, attempt, step, status, time.monotonic() - started)
        current_task_id.reset(token)
