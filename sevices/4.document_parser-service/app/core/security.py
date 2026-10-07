import secrets
from fastapi import Header, HTTPException
from app.core.config import get_settings


def require_service_identity(x_internal_token: str | None = Header(default=None)) -> None:
    expected = get_settings().internal_api_token
    if not expected:
        raise HTTPException(503, "Internal API authentication is not configured")
    if not x_internal_token or not secrets.compare_digest(x_internal_token, expected):
        raise HTTPException(401, "Invalid service identity")
