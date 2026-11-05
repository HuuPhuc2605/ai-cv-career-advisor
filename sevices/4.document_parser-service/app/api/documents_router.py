import asyncio
from uuid import UUID
from urllib.parse import unquote
from typing import Literal
from functools import lru_cache
import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Query
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.runtime import get_job_store, build_storage
from app.schemas.extracted_data import ExtractedCvData

router = APIRouter(prefix="/documents", tags=["documents"])


@lru_cache
def jwks_client(url: str):
    return jwt.PyJWKClient(url + "/auth/v1/.well-known/jwks.json")


async def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    settings = get_settings()
    if not settings.supabase_url:
        raise HTTPException(503, "User authentication is not configured")
    token = authorization[7:]
    try:
        url = settings.supabase_url.rstrip("/")
        key = await asyncio.to_thread(jwks_client(url).get_signing_key_from_jwt, token)
        claims = jwt.decode(token, key.key, algorithms=["ES256", "RS256"],
            issuer=url + "/auth/v1", audience=settings.jwt_audience,
            options={"require": ["exp", "sub", "iss", "aud"]})
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, 'Identity provider unavailable') from None
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Invalid authentication") from None
    if claims.get('role') != 'authenticated':
        raise HTTPException(401, 'Invalid authentication role')
    from app.core.supabase import get_supabase, SupabaseError
    user = str(claims['sub'])
    try:
        access = await asyncio.to_thread(get_supabase().request, 'POST', 'rpc/user_access', {'p_user_id': user})
    except (SupabaseError, RuntimeError, ValueError):
        raise HTTPException(503, 'Account status unavailable') from None
    if not isinstance(access, dict) or not isinstance(access.get('blocked'), bool):
        raise HTTPException(503, 'Account status unavailable')
    if access['blocked']:
        raise HTTPException(403, 'Account is blocked')
    return user


@router.get("/{cv_id}")
def latest(cv_id: str, task_id: str | None = Query(default=None, alias="taskId"),
           user_id: str = Depends(current_user)) -> dict:
    try:
        row = get_job_store().latest(cv_id, user_id)
        if task_id is not None and (not row or row["task_id"] != task_id):
            pending = get_job_store().pending_workflow(cv_id, user_id, task_id)
            if pending:
                return {"jobId": None, "taskId": task_id, "state": "PENDING",
                        "documentVersion": pending["version"], "result": None}
    except Exception:
        raise HTTPException(503, "Parser persistence unavailable") from None
    if not row or (task_id is not None and row["task_id"] != task_id):
        raise HTTPException(404, "Document not found")
    return {"jobId": row["id"], "taskId": row["task_id"], "state": row["state"], "documentVersion": row["version"],
            "result": row["result"]}


@router.delete("/{cv_id}")
def delete(cv_id: str, user_id: str = Depends(current_user)) -> dict:
    try:
        get_job_store().delete_document(cv_id, user_id, build_storage())
    except LookupError:
        raise HTTPException(404, "Document not found") from None
    except Exception:
        raise HTTPException(503, "Document deletion unavailable") from None
    return {"cvId": cv_id, "deleted": True}


@router.post("", status_code=201)
async def upload(request: Request, filename: str = Query(min_length=1, max_length=255),
                 document_type: Literal["cv", "jd"] = Query(default="cv", alias="documentType"),
                 idempotency_key: str = Header(alias="Idempotency-Key"),
                 document_name: str | None = Header(default=None, alias='X-Document-Name', max_length=3072),
                 user_id: str = Depends(current_user)) -> dict:
    from uuid import UUID
    from app.services.document_upload import DocumentUploadService, UploadValidationError
    from app.core.supabase import SupabaseError
    try:
        UUID(idempotency_key)
    except ValueError:
        raise HTTPException(400, "Idempotency-Key must be a UUID") from None
    settings = get_settings()
    try:
        display_filename = unquote(document_name, errors='strict') if document_name else filename
    except UnicodeError:
        raise HTTPException(400, 'Invalid document name') from None
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > settings.max_file_size_bytes:
            raise HTTPException(413, "CV_FILE_TOO_LARGE")
        content.extend(chunk)
    try:
        def perform_upload():
            return DocumentUploadService(settings.max_file_size_bytes).upload(
                bytes(content), filename, user_id, idempotency_key, document_type, display_filename=display_filename)
        return await asyncio.to_thread(perform_upload)
    except UploadValidationError as error:
        raise HTTPException(400, str(error)) from None
    except SupabaseError as error:
        raise HTTPException(409 if error.code == "23505" else 503,
                            "Upload metadata unavailable or conflicted") from None
    except Exception:
        raise HTTPException(503, "Document storage unavailable") from None


class RevisionRequest(BaseModel):
    parent_id: str = Field(alias="parentId")
    data: ExtractedCvData
    request_id: UUID | None = Field(default=None, alias="requestId")


@router.post("/{cv_id}/revisions", status_code=201)
def revise(cv_id: str, body: RevisionRequest, user_id: str = Depends(current_user)) -> dict:
    try:
        revision_id = get_job_store().revise(cv_id, user_id, body.parent_id,
            body.data.model_dump(mode="json", by_alias=True), request_id=body.request_id)
        return {"revisionId": revision_id}
    except LookupError:
        raise HTTPException(404, "Parent revision not found") from None
    except ValueError:
        raise HTTPException(409, "Revision conflict") from None
    except PermissionError:
        raise HTTPException(403, "Document access denied") from None


@router.post("/revisions/{revision_id}/confirm")
def confirm(revision_id: str, user_id: str = Depends(current_user)) -> dict:
    try:
        get_job_store().confirm(revision_id, user_id)
        return {"revisionId": revision_id, "confirmed": True}
    except LookupError:
        raise HTTPException(404, "Revision not found") from None
    except ValueError:
        raise HTTPException(409, "Revision conflict") from None
    except PermissionError:
        raise HTTPException(403, "Document access denied") from None
