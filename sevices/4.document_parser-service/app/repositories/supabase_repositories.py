import uuid
import logging
import time
import json
import re
import threading
from datetime import datetime
from app.core.supabase import SupabaseError, get_supabase
from app.core.timing import current_task_id

_catalog_lock = threading.Lock()
SKILL_CATALOG_TTL_SECONDS = 300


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
        rows = self.client.rows("cvs", select="document_type", id="eq." + event.cv_id,
                                deleted_at="is.null", limit="1")
        if not rows:
            raise LookupError("Document not found")
        role = rows[0].get("document_type")
        if role not in ("cv", "jd"):
            raise ValueError("Invalid document role")
        request = event.model_dump(mode="json", by_alias=True)
        request["documentType"] = role
        return self.call("accept", request=request,
                         explicit_version="document_version" in event.model_fields_set)

    def claim(self, job_id: str, seconds: int) -> dict | None:
        return self.call("claim", job_id=job_id, seconds=seconds, token=uuid.uuid4().hex)

    def retry_later(self, job: dict, delay: int) -> bool:
        return self.call("retry", job_id=job["id"], token=job["lease_token"], delay=delay)

    def finish(self, job: dict, payload: dict, routing_key: str, save_analysis=False) -> bool:
        return self.call("finish", job_id=job["id"], token=job["lease_token"],
                         payload=payload, routing_key=routing_key, save_analysis=save_analysis)

    def recoverable(self) -> list[str]:
        # Start with active Workflows so stale PENDING rows cannot occupy the
        # old RPC's first 50 slots and starve valid jobs indefinitely.
        def in_filter(values):
            return "in.(" + ",".join(json.dumps(value) for value in values) + ")"
        workflows = self.client.rows("workflows", select="id,current_state,retry_count,started_at,deleted_at",
                                     current_state="eq.PARSING", deleted_at="is.null", limit="100")
        if not workflows:
            return []
        jobs = self.client.rows("parser_jobs", select="id,task_id,attempt,created_at",
            task_id=in_filter([row["id"] for row in workflows]), order="created_at", limit="50",
            **{"or": "(state.eq.PENDING,and(state.eq.RUNNING,lease_until.lt.now))"})
        by_id = {row["id"]: row for row in workflows}
        eligible = []
        for job in jobs:
            workflow = by_id.get(job["task_id"])
            if (not workflow or workflow["deleted_at"] is not None
                    or workflow["current_state"] != "PARSING"
                    or workflow["retry_count"] != job["attempt"]):
                continue
            if (datetime.fromisoformat(job["created_at"].replace("Z", "+00:00"))
                    < datetime.fromisoformat(workflow["started_at"].replace("Z", "+00:00"))):
                continue
            eligible.append(job["id"])
        return eligible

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
        row = self.call("latest", cv_id=cv_id, user_id=user_id)
        if row and row["state"] in ("PENDING", "RUNNING"):
            workflows = self.client.rows("workflows", select="current_state,updated_at",
                id="eq." + row["task_id"], user_id="eq." + row["user_id"], limit="1")
            if workflows and workflows[0]["current_state"] in ("FAILED", "CANCELLED", "COMPLETED"):
                # Only this old job, created before the observed terminal
                # transition, may be cancelled. A concurrent force-retry creates
                # a later job and is untouched. A concurrent finish wins its
                # conditional state update and the fresh read preserves it.
                self.client.request("PATCH", "parser_jobs",
                    {"state": "CANCELLED", "lease_token": None, "lease_until": None},
                    {"id": "eq." + row["id"], "state": "in.(PENDING,RUNNING)",
                     "created_at": "lte." + workflows[0]["updated_at"]})
                row = self.call("latest", cv_id=cv_id, user_id=user_id)
        return row

    def pending_workflow(self, cv_id: str, user_id: str, task_id: str) -> dict | None:
        """Return the owner-bound document version while the job row is racing in."""
        documents = self.client.rows(
            "cvs", select="id,version", id="eq." + cv_id,
            user_id="eq." + user_id, deleted_at="is.null", limit="1")
        if not documents:
            return None
        workflows = self.client.rows(
            "workflows", select="id,current_state", id="eq." + task_id,
            cv_id="eq." + cv_id, user_id="eq." + user_id,
            deleted_at="is.null", limit="1")
        if not workflows or workflows[0].get("current_state") not in ("PENDING", "PARSING"):
            return None
        return {"task_id": task_id, "version": documents[0]["version"]}

    def check_schema(self) -> None:
        from app.core.capability_cache import check_capability
        def probe():
            result = self.call("health")
            if not isinstance(result, dict) or result.get("status") != "ready" or result.get("contractVersion") != 2:
                raise RuntimeError("Apply Parser consistency migration003")
        check_capability(self.client, "job-schema-v2", probe)

    def revise(self, cv_id: str, user_id: str, parent_id: str, data: dict, request_id=None) -> str:
        revision_id = (uuid.uuid5(uuid.NAMESPACE_URL, json.dumps([user_id, cv_id, parent_id, str(request_id)])).hex
                       if request_id else uuid.uuid4().hex)
        try:
            return self.call("revise", cv_id=cv_id, user_id=user_id, parent_id=parent_id,
                             data=data, revision_id=revision_id)
        except ValueError:
            if request_id:
                rows = self.client.rows("parser_revisions", select="id,data,parent_id",
                    id="eq." + revision_id, cv_id="eq." + cv_id, user_id="eq." + user_id, limit="1")
                if rows and rows[0]["parent_id"] == parent_id and rows[0]["data"] == data:
                    return revision_id
            raise

    def confirm(self, revision_id: str, user_id: str) -> None:
        self.call("confirm", revision_id=revision_id, user_id=user_id)

    def delete_account(self, user_id: str, request_id: str, storage) -> None:
        references = self.call("delete_start", user_id=user_id, request_id=request_id)
        if hasattr(storage, "delete_owner_cache"):
            storage.delete_owner_cache(user_id)
        for reference in references:
            storage.delete(reference)
        self.call("delete_finish", user_id=user_id, request_id=request_id)

    def delete_document(self, cv_id: str, user_id: str, storage) -> None:
        rows = self.client.rows("cvs", select="id,file_url", id="eq." + cv_id,
                                user_id="eq." + user_id, deleted_at="is.null", limit="1")
        if not rows:
            raise LookupError("Document not found")
        self.client.request("PATCH", "cvs", {"deleted_at": datetime.utcnow().isoformat() + "Z"},
                            {"id": "eq." + cv_id, "user_id": "eq." + user_id, "deleted_at": "is.null"})
        reference = rows[0].get("file_url")
        if reference:
            storage.delete(reference)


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

    def find_many(self, names: list[str]) -> dict[str, str]:
        if not names:
            return {}
        if time.monotonic() < getattr(self.client, "skill_batch_missing_until", 0):
            return self._catalog_many(names)
        try:
            result = self.client.request("POST", "rpc/parser_skills_lookup", {"p_names": names})
        except SupabaseError as exc:
            if exc.status != 404 or exc.code != "PGRST202":
                raise
            # Capability cache; catalog metadata has a separate bounded snapshot.
            self.client.skill_batch_missing_until = time.monotonic() + 60
            logging.getLogger(__name__).warning("taskId=%s step=SKILL_LOOKUP batchRpc=MISSING fallback=catalog migration=005", current_task_id.get())
            return self._catalog_many(names)
        if not isinstance(result, dict) or any(not isinstance(key, str) or not isinstance(value, str)
                                               for key, value in result.items()):
            raise SupabaseError(502)
        logging.getLogger(__name__).info("taskId=%s step=SKILL_RPC count=1 mode=batch", current_task_id.get())
        return result

    def _catalog_many(self, names: list[str]) -> dict[str, str]:
        # Only shared skill names are cached, never CV text/results or owners.
        # Client identity isolates projects; lock prevents a parallel cold-read stampede.
        with _catalog_lock:
            snapshot = getattr(self.client, "skill_catalog_snapshot", None)
            if snapshot and snapshot[0] > time.monotonic():
                catalog = snapshot[1]
                pages = 0
            else:
                catalog = {}
                offset = 0
                pages = 0
                while True:
                    rows = self.client.rows("skills", select="id,name", order="id", limit="1000", offset=str(offset))
                    pages += 1
                    for row in rows:
                        key = re.sub(r"\s+", " ", row["name"].strip().lower())
                        catalog.setdefault(key, row["name"])
                    if len(rows) < 1000:
                        break
                    offset += len(rows)
                # Publish only after every page succeeds; expiry never extends on hits.
                self.client.skill_catalog_snapshot = (
                    time.monotonic() + SKILL_CATALOG_TTL_SECONDS, catalog)
        logging.getLogger(__name__).info("taskId=%s step=SKILL_RPC count=%d mode=catalog", current_task_id.get(), pages)
        return {name: catalog[name] for name in names if name in catalog}
