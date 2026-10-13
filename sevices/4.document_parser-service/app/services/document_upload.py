"""Upload raw CV files; Workflow remains responsible for starting processing."""
from uuid import UUID

from app.services.file_validator import FileValidator
from app.core.supabase import get_supabase
from app.runtime import build_storage


class UploadValidationError(ValueError):
    pass


class UploadRepository:
    def register_document(self, cv_id: str, owner: str, reference: str, kind: str,
                          digest: str, document_type: str) -> dict:
        return get_supabase().request("POST", "rpc/parser_register_document", {
            "p_cv_id": cv_id, "p_user_id": owner, "p_file_url": reference,
            "p_file_type": kind.upper(), "p_file_hash": digest, "p_document_type": document_type,
        })

    def check_schema(self) -> None:
        result = get_supabase().request("POST", "rpc/parser_upload_health", {})
        if not isinstance(result, dict) or result.get("status") != "ready" or result.get("contractVersion") != 1:
            raise RuntimeError("Apply Parser upload migration 004")

    def register(self, cv_id: str, owner: str, reference: str, kind: str, digest: str) -> dict:
        return get_supabase().request("POST", "rpc/parser_register_upload", {
            "p_cv_id": cv_id, "p_user_id": owner, "p_file_url": reference,
            "p_file_type": kind.upper(), "p_file_hash": digest,
        })


class DocumentUploadService:
    def __init__(self, limit: int, storage=None, repository=None):
        self.validator = FileValidator(limit)
        self.storage = storage or build_storage()
        self.repository = repository or UploadRepository()

    def upload(self, content: bytes, filename: str, owner: str, upload_id: str,
               document_type: str = "cv") -> dict:
        if document_type not in ("cv", "jd"):
            raise UploadValidationError("DOCUMENT_ROLE_INVALID")
        identity = UUID(upload_id)
        kind = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        validation = self.validator.validate(content, kind)
        if not validation.ok:
            raise UploadValidationError(validation.reason)
        digest = self.validator.checksum(content)
        self.repository.check_schema()
        # User filename never becomes an object path. Hash prevents overwriting a
        # different payload when an idempotency key is accidentally reused.
        key = f"cv/{owner}/{identity}/{digest}.{kind}"
        mime = "application/pdf" if kind == "pdf" else (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        reference = self.storage.upload(content, key, mime)
        if document_type == "jd":
            row = self.repository.register_document("cv_" + identity.hex, owner, reference, kind, digest, document_type)
        else:
            row = self.repository.register("cv_" + identity.hex, owner, reference, kind, digest)
        if row["file_url"] != reference:
            # A confirmed deduplication result makes this candidate unreferenced.
            self.storage.delete(reference)
        # Do not delete on ambiguous RPC failure: it may already have committed.
        return {"cvId": row["id"], "documentVersion": row["version"], "fileType": row["file_type"]}
