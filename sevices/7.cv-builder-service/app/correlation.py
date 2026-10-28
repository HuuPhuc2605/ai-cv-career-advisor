from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import Request, Response


REQUEST_ID_HEADER = "X-Request-Id"


def request_id(request: Request) -> str:
    value = request.headers.get(REQUEST_ID_HEADER)
    try:
        UUID(value or "")
        return value  # type: ignore[return-value]
    except (ValueError, AttributeError):
        return str(uuid4())


async def correlation_middleware(request: Request, call_next) -> Response:
    correlation_id = request_id(request)
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = correlation_id
    return response
