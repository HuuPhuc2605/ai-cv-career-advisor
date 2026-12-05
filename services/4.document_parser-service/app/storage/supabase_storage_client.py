"""Private Supabase objects; references are metadata, never arbitrary URLs."""
import asyncio
import re
import time
from urllib.parse import quote, urlparse

import httpx

from app.storage.object_storage_client import FileSizeError, FileSourceError


class StorageError(RuntimeError):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"Storage operation failed (HTTP {status})")


class SupabaseStorageClient:
    def __init__(self, url: str, key: str, bucket: str, max_bytes: int,
                 timeout: float = 15, legacy_storage=None,
                 transport: httpx.BaseTransport | None = None) -> None:
        origin = urlparse(url)
        if (origin.scheme != "https" or not origin.hostname or origin.username
                or origin.password or origin.query or origin.fragment
                or origin.path not in ("", "/")):
            raise ValueError("SUPABASE_URL must be an HTTPS origin")
        if not key.startswith(("sb_secret_", "eyJ")):
            raise ValueError("A backend Supabase key is required")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", bucket):
            raise ValueError("Invalid storage bucket")
        headers = {"apikey": key}
        if key.startswith("eyJ"):
            headers["Authorization"] = "Bearer " + key
        self.bucket = bucket
        self.max_bytes = max_bytes
        self.legacy_storage = legacy_storage
        self._ready_until = 0.0
        self.http = httpx.Client(base_url=url.rstrip("/") + "/storage/v1/",
                                 headers=headers, timeout=timeout, transport=transport,
                                 follow_redirects=False)

    def resolve(self, reference: str) -> str:
        parsed = urlparse(reference)
        if (parsed.scheme != "supabase" or parsed.netloc != self.bucket
                or parsed.query or parsed.fragment):
            raise FileSourceError("Object source is not allowed")
        key = parsed.path.removeprefix("/")
        self._validate_key(key)
        return key

    @staticmethod
    def _validate_key(key: str) -> None:
        # Application-generated UUID/hash paths only. Reject encoded traversal too.
        if (not key.startswith("cv/") or not re.fullmatch(r"[a-zA-Z0-9_./-]+", key)
                or any(part in ("", ".", "..") for part in key.split("/"))):
            raise FileSourceError("Object key is not allowed")

    def _path(self, key: str) -> str:
        return f"object/{self.bucket}/{quote(key, safe='/')}"

    @staticmethod
    def _check(response: httpx.Response) -> None:
        if not response.is_success:
            raise StorageError(response.status_code)

    def check_ready(self) -> None:
        # Bucket privacy is deployment metadata; avoid a round-trip per upload.
        if time.monotonic() < self._ready_until:
            return
        response = self.http.get(f"bucket/{self.bucket}")
        self._check(response)
        data = response.json()
        if data.get("public") is not False:
            raise RuntimeError("Parser storage bucket must be private")
        self._ready_until = time.monotonic() + 60

    def upload(self, content: bytes, object_key: str, content_type: str) -> str:
        self._validate_key(object_key)
        if len(content) > self.max_bytes:
            raise FileSizeError("Document exceeds size limit")
        # Also guards against an operator accidentally making the bucket public.
        self.check_ready()
        response = self.http.post(self._path(object_key), content=content,
                                  headers={"Content-Type": content_type, "x-upsert": "true"})
        self._check(response)
        return f"supabase://{self.bucket}/{object_key}"

    async def download(self, reference: str) -> bytes:
        if urlparse(reference).scheme in ("s3", "https") and self.legacy_storage:
            return await self.legacy_storage().download(reference)
        return await asyncio.to_thread(self._download, self.resolve(reference))

    def _download(self, key: str) -> bytes:
        # A bound on received bytes applies even when Content-Length is absent.
        with self.http.stream("GET", self._path(key), headers={"Accept-Encoding": "identity"}) as response:
            self._check(response)
            if int(response.headers.get("Content-Length", "0")) > self.max_bytes:
                raise FileSizeError("Document exceeds size limit")
            content = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                if len(content) + len(chunk) > self.max_bytes:
                    raise FileSizeError("Document exceeds size limit")
                content.extend(chunk)
            return bytes(content)

    def delete(self, reference: str) -> None:
        if urlparse(reference).scheme in ("s3", "https") and self.legacy_storage:
            self.legacy_storage().delete(reference)
            return
        key = self.resolve(reference)
        response = self.http.request("DELETE", f"object/{self.bucket}", json={"prefixes": [key]})
        self._check(response)
