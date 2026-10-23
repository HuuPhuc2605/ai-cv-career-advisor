import os
from functools import lru_cache
from urllib.parse import urlparse
import httpx
import jwt
from fastapi import Header, HTTPException


class PersistenceError(RuntimeError):
    def __init__(self, status: int, code: str = ""):
        self.status, self.code = status, code
        super().__init__("Persistence unavailable")


class Backend:
    def __init__(self, url: str, key: str, transport=None):
        parsed = urlparse(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
            raise ValueError("SUPABASE_URL must be an HTTPS origin")
        if not key.startswith(("sb_secret_", "eyJ")):
            raise ValueError("Backend secret key required")
        headers = {"apikey": key, "Prefer": "return=representation"}
        if key.startswith("eyJ"):
            headers["Authorization"] = "Bearer " + key
        self.http = httpx.Client(base_url=url.rstrip("/") + "/rest/v1/", headers=headers,
                                 timeout=15, follow_redirects=False, transport=transport)

    def request(self, method, path, body=None, params=None):
        try:
            reply = self.http.request(method, path, json=body, params=params)
        except httpx.HTTPError:
            raise PersistenceError(503) from None
        if not reply.is_success:
            try:
                code = reply.json().get("code", "")
            except (ValueError, AttributeError):
                code = ""
            raise PersistenceError(reply.status_code, code)
        try:
            return reply.json() if reply.content else None
        except ValueError:
            raise PersistenceError(502) from None

    def rpc(self, name, **args):
        return self.request("POST", "rpc/" + name, args)

    def rows(self, table, **params):
        value = self.request("GET", table, params=params)
        if not isinstance(value, list):
            raise PersistenceError(502)
        return value


@lru_cache
def backend():
    return Backend(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])


@lru_cache
def jwks():
    return jwt.PyJWKClient(os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/.well-known/jwks.json",
                           timeout=10)


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    token = authorization[7:]
    try:
        # Optional bounded clock tolerance; other services retain strict default zero.
        clock_skew = int(os.getenv("JWT_CLOCK_SKEW_SECONDS", "0"))
        if not 0 <= clock_skew <= 30:
            raise HTTPException(503, "Invalid identity clock tolerance")
        key = jwks().get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["ES256", "RS256"],
            leeway=clock_skew,
            issuer=os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1",
            audience=os.getenv("JWT_AUDIENCE", "authenticated"),
            options={"require": ["exp", "sub", "iss", "aud"]})
        if claims.get('role') != 'authenticated':
            raise HTTPException(401, 'Invalid authentication role')
        user = str(claims["sub"])
        try:
            access = backend().rpc('user_access', p_user_id=user)
        except (PersistenceError, KeyError, ValueError):
            raise HTTPException(503, 'Account status unavailable') from None
        if not isinstance(access, dict) or not isinstance(access.get('blocked'), bool):
            raise HTTPException(503, 'Account status unavailable')
        if access['blocked']:
            raise HTTPException(403, 'Account is blocked')
        return user
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Identity provider unavailable") from None
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Invalid authentication") from None


def api_failure(error: PersistenceError):
    if error.code in ("P0002", "42501"):
        raise HTTPException(404, "Resource not found") from None
    if error.code in ("23505", "22023", "P0001"):
        raise HTTPException(409, "Input version or request conflict") from None
    raise HTTPException(503, "Persistence unavailable; verify migrations") from None
