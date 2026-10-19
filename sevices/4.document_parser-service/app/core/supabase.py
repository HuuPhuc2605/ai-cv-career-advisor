"""Backend-only PostgREST client. Never expose provider bodies or credentials."""
from functools import lru_cache
import os
from urllib.parse import urlparse
import httpx
from app.core.config import get_settings


class SupabaseError(RuntimeError):
    def __init__(self, status: int, code: str = "") -> None:
        self.status = status
        self.code = code
        super().__init__(f"Supabase operation failed (HTTP {status})")


class SupabaseClient:
    def __init__(self, url: str, key: str, timeout: float = 10,
                 transport: httpx.BaseTransport | None = None) -> None:
        parsed = urlparse(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
            raise ValueError("SUPABASE_URL must be an HTTPS origin")
        if not key or not key.startswith(("sb_secret_", "eyJ")):
            raise ValueError("SUPABASE_SECRET_KEY must be a backend key")
        headers = {"apikey": key, "Content-Type": "application/json"}
        if key.startswith("eyJ"):
            headers["Authorization"] = "Bearer " + key
        self.http = httpx.Client(base_url=url.rstrip("/") + "/rest/v1/",
                                 headers=headers, timeout=timeout, transport=transport,
                                 follow_redirects=False)

    def request(self, method: str, path: str, body=None, params=None):
        try:
            response = self.http.request(method, path, json=body, params=params)
        except httpx.HTTPError:
            raise SupabaseError(503) from None
        if not response.is_success:
            try:
                code = response.json().get("code", "")
            except (ValueError, AttributeError):
                code = ""
            raise SupabaseError(response.status_code, code) from None
        try:
            return response.json() if response.content else None
        except ValueError:
            raise SupabaseError(502) from None

    def rows(self, table: str, **params) -> list[dict]:
        result = self.request("GET", table, params=params)
        if not isinstance(result, list):
            raise SupabaseError(502)
        return result

    def rpc(self, operation: str, args: dict):
        return self.request("POST", "rpc/parser_operation", {"p_operation": operation, "p_args": args})


def get_supabase() -> SupabaseClient:
    return _get_supabase_for_process(os.getpid())


@lru_cache(maxsize=4)
def _get_supabase_for_process(process_id: int) -> SupabaseClient:
    # A Celery child must never reuse a parent's HTTP sockets after fork.
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required")
    return SupabaseClient(settings.supabase_url, settings.supabase_secret_key,
                           settings.supabase_timeout_ms / 1000)
