from fastapi import APIRouter, HTTPException

from app.runtime import get_status_repository

router = APIRouter(prefix="/internal", tags=["internal"])


@router.get("/parse/{cv_id}")
def get_parse_status(cv_id: str) -> dict[str, object]:
    try:
        repository = get_status_repository()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    result = repository.get_latest_by_cv_id(cv_id)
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
        status_code=501,
        detail="Retry dispatch requires the shared CV schema and event publisher wiring",
    )
