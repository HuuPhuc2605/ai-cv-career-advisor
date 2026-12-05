"""Upload raw CV files; Workflow remains responsible for starting processing."""
import logging
from uuid import UUID

from app.services.file_validator import FileValidator
from app.core.supabase import get_supabase, SupabaseError
from app.runtime import build_storage
from app.core.timing import timed_step


class UploadValidationError(ValueError):
    pass


class UploadRepository:
    def save_filename(self, cv_id: str, owner: str, filename: str) -> None:
        try:
            get_supabase().request('POST', 'rpc/parser_history', {'p_user_id': owner,
                'p_args': {'operation': 'filename', 'cvId': cv_id, 'filename': filename}})
        except SupabaseError as error:
            if error.status != 404 or error.code != 'PGRST202':
                raise
            # Rolling deployment: display metadata must not disable core upload.
            logging.getLogger(__name__).warning(
                'Original filename not saved: apply Parser history migration 202610150007_history.sql')

    def register_document(self, cv_id: str, owner: str, reference: str, kind: str,
                          digest: str, document_type: str) -> dict:
        return get_supabase().request("POST", "rpc/parser_register_document", {
            "p_cv_id": cv_id, "p_user_id": owner, "p_file_url": reference,
            "p_file_type": kind.upper(), "p_file_hash": digest, "p_document_type": document_type,
        })

    def check_schema(self) -> None:
        from app.core.capability_cache import check_capability
        from app.core.config import get_settings
        provider = get_settings().storage_provider
        check_capability(get_supabase(), "upload-schema-" + provider,
                         lambda: self._check_schema(provider))

    def _check_schema(self, provider: str) -> None:
        result = get_supabase().request("POST", "rpc/parser_upload_health", {})
        if not isinstance(result, dict) or result.get("status") != "ready" or result.get("contractVersion") != 1:
            raise RuntimeError("Apply Parser upload migration 004")
        if (provider == "supabase"
                and "supabase" not in result.get("storageSchemes", [])):
            raise RuntimeError("Apply Parser Supabase Storage migration 009")

    def register(self, cv_id: str, owner: str, reference: str, kind: str, digest: str) -> dict:
        return get_supabase().request("POST", "rpc/parser_register_upload", {
            "p_cv_id": cv_id, "p_user_id": owner, "p_file_url": reference,
            "p_file_type": kind.upper(), "p_file_hash": digest,
        })

    def replace_legacy_reference(self, cv_id: str, owner: str, digest: str,
                                 reference: str) -> None:
        """Repair a deduplicated row whose old S3 object is no longer readable.

        Upload deduplication can return a row created before the Supabase Storage
        rollout.  The new object is already stored privately, so atomically bind
        that object to the owner/hash-matched row before starting a workflow.
        """
        client = get_supabase()
        client.request("PATCH", "cvs", {
            "file_url": reference,
        }, {
            "id": "eq." + cv_id,
            "user_id": "eq." + owner,
            "file_hash": "eq." + digest,
            "deleted_at": "is.null",
        })
        rows = client.rows("cvs", select="id,file_url", id="eq." + cv_id,
                           user_id="eq." + owner, file_hash="eq." + digest,
                           deleted_at="is.null", limit="1")
        if not rows or rows[0].get("file_url") != reference:
            raise RuntimeError("Upload reference could not be repaired")


class DocumentUploadService:
    def __init__(self, limit: int, storage=None, repository=None):
        self.validator = FileValidator(limit)
        self.storage = storage or build_storage()
        self.repository = repository or UploadRepository()

    def upload(self, content: bytes, filename: str, owner: str, upload_id: str,
               document_type: str = "cv", display_filename: str | None = None) -> dict:
        if document_type not in ("cv", "jd"):
            raise UploadValidationError("DOCUMENT_ROLE_INVALID")
        identity = UUID(upload_id)
        kind = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        validation = self.validator.validate(content, kind)
        if not validation.ok:
            raise UploadValidationError(validation.reason)
        digest = self.validator.checksum(content)
        trace_id = "cv_" + identity.hex
        with timed_step("UPLOAD_SCHEMA", trace_id):
            self.repository.check_schema()
        # User filename never becomes an object path. Hash prevents overwriting a
        # different payload when an idempotency key is accidentally reused.
        key = f"cv/{owner}/{identity}/{digest}.{kind}"
        mime = "application/pdf" if kind == "pdf" else (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        with timed_step("UPLOAD_STORAGE", trace_id):
            reference = self.storage.upload(content, key, mime)
        with timed_step("UPLOAD_REGISTER", trace_id):
            if document_type == "jd":
                row = self.repository.register_document(trace_id, owner, reference, kind, digest, document_type)
            else:
                row = self.repository.register(trace_id, owner, reference, kind, digest)
        if row["file_url"] != reference:
            # Rows created before the Supabase Storage rollout may still point
            # at an unavailable S3 object.  Keep the new private object and
            # repair that owner/hash-matched row before Workflow reads it.
            old_reference = str(row["file_url"])
            if (reference.startswith("supabase://")
                    and old_reference.startswith(("s3://", "https://"))
                    and hasattr(self.repository, "replace_legacy_reference")):
                self.repository.replace_legacy_reference(row["id"], owner, digest, reference)
                row["file_url"] = reference
            else:
                # A confirmed deduplication result makes this candidate
                # unreferenced when no legacy repair is applicable.
                self.storage.delete(reference)
        # Keep only a display name, never a local path or control characters.
        display_name = (display_filename or filename).replace('\\', '/').rsplit('/', 1)[-1]
        display_name = ''.join(char for char in display_name if char.isprintable())[:255]
        with timed_step("UPLOAD_FILENAME", trace_id):
            self.repository.save_filename(row['id'], owner, display_name or 'document.' + kind)
        # Do not delete on ambiguous RPC failure: it may already have committed.
        return {"cvId": row["id"], "documentVersion": row["version"], "fileType": row["file_type"]}
