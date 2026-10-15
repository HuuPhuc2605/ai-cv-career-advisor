"""Leased jobs; authoritative input always comes from persistence."""
import threading
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.jd_matching import Document


class MatchCommand(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, strict=True)
    task_id: str = Field(alias="taskId", min_length=1, max_length=200, pattern=r"^[A-Za-z0-9_-]+$")
    attempt: int = Field(ge=0, le=100)


class JobProcessor:
    def __init__(self, store, matcher):
        self.store, self.matcher = store, matcher
        self.lock = threading.Lock()

    def process(self, payload: dict) -> None:
        command = MatchCommand.model_validate(payload)
        # Consumer/recovery share inference slot; claim only after acquiring it.
        with self.lock:
            token = uuid.uuid4().hex
            job = self.store.rpc("matcher_jd_claim", p_task_id=command.task_id,
                                 p_attempt=command.attempt, p_token=token)
            if job is None:
                return
            try:
                result = self.matcher.match(Document.model_validate(job["cv"]),
                                            Document.model_validate(job["jd"]))
                output = result.model_dump(mode="json", by_alias=True)
                output.update(mode=job.get("mode", "specific_jd"), reference=job.get("reference"))
            except (ValueError, TypeError, KeyError):
                self.store.rpc("matcher_jd_finish", p_task_id=command.task_id,
                               p_token=token, p_result=None, p_error="MATCH_INPUT_INVALID")
                return
            except Exception:
                self.store.rpc("matcher_jd_release", p_task_id=command.task_id, p_token=token)
                raise
            # Finish failure leaves the durable lease for recovery, never becomes input error.
            self.store.rpc("matcher_jd_finish", p_task_id=command.task_id,
                           p_token=token, p_result=output, p_error=None)
