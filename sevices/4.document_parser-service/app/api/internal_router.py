from fastapi import APIRouter, HTTPException, Depends
from app.core.security import require_service_identity

from app.runtime import get_status_repository
from app.runtime import get_job_store

router = APIRouter(prefix="/internal", tags=["internal"],
                   dependencies=[Depends(require_service_identity)])


@router.get("/parse/{cv_id}")
def get_parse_status(cv_id: str) -> dict[str, object]:
    try:
        result = get_job_store().latest(cv_id)
    except Exception:
        raise HTTPException(status_code=503, detail="Parser persistence unavailable") from None
    if result is None:
        raise HTTPException(status_code=404, detail="Parse analysis not found")
    return dict(result)


@router.post("/parse/{cv_id}/retry", status_code=202)
def retry_parse(cv_id: str) -> dict[str, object]:
    try:
        repository = get_status_repository()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    try:
        request = repository.get_retry_request(cv_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="CV not found") from exc
    raise HTTPException(
        status_code=409,
        detail="Request retry through Workflow so taskId and attempt remain consistent",
    )
