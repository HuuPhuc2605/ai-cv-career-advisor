import uuid
from app.core.supabase import SupabaseError, get_supabase


class SupabaseJobStore:
    def __init__(self, client=None) -> None:
        self.client = client or get_supabase()

    def call(self, operation: str, **args):
        try:
            return self.client.rpc(operation, args)
        except SupabaseError as exc:
            if exc.code == "42501":
                raise PermissionError("Document access denied") from None
            if exc.code == "P0002":
                raise LookupError("Document not found") from None
            if exc.code in ("23505", "22023", "P0001"):
                raise ValueError("Document state or request conflict") from None
            raise

    def accept(self, event) -> str:
        return self.call("accept", request=event.model_dump(mode="json", by_alias=True),
                         explicit_version="document_version" in event.model_fields_set)

    def claim(self, job_id: str, seconds: int) -> dict | None:
        return self.call("claim", job_id=job_id, seconds=seconds, token=uuid.uuid4().hex)

    def retry_later(self, job: dict, delay: int) -> None:
        self.call("retry", job_id=job["id"], token=job["lease_token"], delay=delay)

    def finish(self, job: dict, payload: dict, routing_key: str, save_analysis=False) -> bool:
        return self.call("finish", job_id=job["id"], token=job["lease_token"],
                         payload=payload, routing_key=routing_key, save_analysis=save_analysis)

    def recoverable(self) -> list[str]:
        return self.call("recoverable")

    def relay(self, publisher) -> int:
        count = 0
        for _ in range(50):
            token = uuid.uuid4().hex
            row = self.call("outbox_claim", token=token)
            if row is None:
                break
            publisher.publish(row["routing_key"], row["payload"])
            self.call("outbox_sent", job_id=row["id"], token=token)
            count += 1
        return count

    def latest(self, cv_id: str, user_id=None):
        return self.call("latest", cv_id=cv_id, user_id=user_id)

    def check_schema(self) -> None:
        result = self.call("health")
        if not isinstance(result, dict) or result.get("status") != "ready" or result.get("contractVersion") != 2:
            raise RuntimeError("Apply Parser consistency migration003")

    def revise(self, cv_id: str, user_id: str, parent_id: str, data: dict) -> str:
        return self.call("revise", cv_id=cv_id, user_id=user_id, parent_id=parent_id,
                         data=data, revision_id=uuid.uuid4().hex)

    def confirm(self, revision_id: str, user_id: str) -> None:
        self.call("confirm", revision_id=revision_id, user_id=user_id)

    def delete_account(self, user_id: str, request_id: str, storage) -> None:
        references = self.call("delete_start", user_id=user_id, request_id=request_id)
        for reference in references:
            storage.delete(reference)
        self.call("delete_finish", user_id=user_id, request_id=request_id)


class SupabaseParserRepository:
    def __init__(self, client=None) -> None:
        self.client = client or get_supabase()

    def find_completed_by_hash(self, file_hash: str):
        return None  # Cache requires scoped owner/model/catalog metadata.

    def update_cv_file_metadata(self, cv_id: str, file_url: str, file_hash: str) -> None:
        self.client.request("PATCH", "cvs", {"file_url": file_url, "file_hash": file_hash},
                            {"id": "eq." + cv_id})

    def save_extracted_data(self, task_id: str, cv_id: str, data: dict) -> None:
        raise RuntimeError("Runtime results must be committed through parser_operation finish")

    def get_retry_request(self, cv_id: str):
        rows = self.client.rows("cvs", select="id,file_url,file_type", id="eq." + cv_id, limit="1")
        if not rows:
            raise LookupError(cv_id)
        return rows[0]


class SupabaseSkillCatalogRepository:
    def __init__(self, client=None) -> None:
        self.client = client or get_supabase()

    def find_canonical(self, normalized_name: str) -> str | None:
        return self.client.rpc("skill", {"name": normalized_name})
