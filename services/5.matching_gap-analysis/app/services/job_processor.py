"""Leased jobs; authoritative input always comes from persistence."""
import threading
import logging
import time
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.jd_matching import Document
from app.services.jd_matcher_v31 import JdMatcher as JdMatcherV31


class MatchCommand(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, strict=True)
    task_id: str = Field(alias="taskId", min_length=1, max_length=200, pattern=r"^[A-Za-z0-9_-]+$")
    attempt: int = Field(ge=0, le=100)


class JobProcessor:
    def __init__(self, store, matcher, max_concurrency: int = 1, *, use_v31: bool = False):
        self.store, self.matcher = store, matcher
        self.specific_matcher = JdMatcherV31(matcher.encoder) if use_v31 else matcher
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be positive")
        # The database lease remains the authority for duplicate delivery. This
        # semaphore only bounds local CPU/HTTP work in the matcher process.
        self.lock = threading.BoundedSemaphore(max_concurrency)

    def process(self, payload: dict) -> None:
        command = MatchCommand.model_validate(payload)
        # Consumer/recovery share bounded inference slots; claim only after
        # acquiring one so a queued job does not hold a database lease early.
        with self.lock:
            token = uuid.uuid4().hex
            job = self.store.rpc("matcher_jd_claim", p_task_id=command.task_id,
                                 p_attempt=command.attempt, p_token=token)
            if job is None:
                return
            started = time.perf_counter()
            started_ms = int(time.time() * 1000)
            logger = logging.getLogger('matcher.worker')
            try:
                inference_started = time.perf_counter()
                inference_started_ms = int(time.time() * 1000)
                mode = job.get("mode", "specific_jd")
                matcher = self.specific_matcher if mode == "specific_jd" else self.matcher
                result = matcher.match(Document.model_validate(job["cv"]),
                                            Document.model_validate(job["jd"]))
                inference_duration = (time.perf_counter() - inference_started) * 1000
                logger.info('flow_timing service=matcher workflow_id=%s stage=matching_inference start_ms=%s end_ms=%s duration_ms=%.2f status=SUCCESS',
                            command.task_id, inference_started_ms, int(time.time() * 1000), inference_duration)
                output = result.model_dump(mode="json", by_alias=True)
                output.update(mode=mode, reference=job.get("reference"))
            except (ValueError, TypeError, KeyError):
                logger.info('workflow_result service=matcher workflow_id=%s outcome=failed', command.task_id)
                self.store.rpc("matcher_jd_finish", p_task_id=command.task_id,
                               p_token=token, p_result=None, p_error="MATCH_INPUT_INVALID")
                return
            except Exception:
                logger.info('workflow_result service=matcher workflow_id=%s outcome=failed', command.task_id)
                self.store.rpc("matcher_jd_release", p_task_id=command.task_id, p_token=token)
                raise
            # Finish failure leaves the durable lease for recovery, never becomes input error.
            self.store.rpc("matcher_jd_finish", p_task_id=command.task_id,
                           p_token=token, p_result=output, p_error=None)
            total_duration = (time.perf_counter() - started) * 1000
            logger.info('flow_timing service=matcher workflow_id=%s stage=matching_total start_ms=%s end_ms=%s duration_ms=%.2f status=SUCCESS',
                        command.task_id, started_ms, int(time.time() * 1000), total_duration)
            logger.info('workflow_result service=matcher workflow_id=%s outcome=success', command.task_id)
