"""Bounded shared raw-byte cache. SQLite transactions fence concurrent deletion.

This is an optional optimization, not the durable job/document repository.
Only backend-generated, owner/hash-bound references are admitted.
"""
import asyncio
from contextlib import contextmanager
import hashlib
import logging
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


def identity(reference: str) -> tuple[str, str] | None:
    parsed = urlparse(reference)
    if parsed.scheme not in ("s3", "supabase") or not parsed.netloc or parsed.query or parsed.fragment:
        return None
    match = re.fullmatch(r"/cv/([0-9a-f-]{36})/[0-9a-f-]{36}/([0-9a-f]{64})\.(?:pdf|docx)", parsed.path)
    return (match[1], match[2]) if match else None


class UploadCache:
    def __init__(self, directory: str, max_bytes: int, ttl: float = 120) -> None:
        root = Path(directory)
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = root / "raw-cache.sqlite3"
        self.max_bytes, self.ttl = max_bytes, ttl
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS objects(reference TEXT PRIMARY KEY, owner TEXT, expires REAL, data BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS blocked(owner TEXT PRIMARY KEY)")
        self.path.chmod(0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def put(self, reference: str, content: bytes) -> None:
        item = identity(reference)
        if not item or len(content) > self.max_bytes or hashlib.sha256(content).hexdigest() != item[1]:
            return
        with self.connection() as db:
            db.execute("DELETE FROM objects WHERE expires<=?", (time.time(),))
            if db.execute("SELECT 1 FROM blocked WHERE owner=?", (item[0],)).fetchone():
                return
            db.execute("DELETE FROM objects WHERE reference=?", (reference,))
            total = db.execute("SELECT coalesce(sum(length(data)),0) FROM objects").fetchone()[0]
            while total + len(content) > self.max_bytes:
                db.execute("DELETE FROM objects WHERE reference=(SELECT reference FROM objects ORDER BY expires LIMIT 1)")
                total = db.execute("SELECT coalesce(sum(length(data)),0) FROM objects").fetchone()[0]
            db.execute("INSERT INTO objects VALUES(?,?,?,?)", (reference, item[0], time.time()+self.ttl, content))

    def get(self, reference: str) -> bytes | None:
        item = identity(reference)
        if not item:
            return None
        with self.connection() as db:
            db.execute("DELETE FROM objects WHERE expires<=?", (time.time(),))
            row = db.execute("SELECT data FROM objects WHERE reference=? AND owner=?", (reference, item[0])).fetchone()
            if row and hashlib.sha256(row[0]).hexdigest() == item[1]:
                return row[0]
        return None

    def discard(self, reference: str) -> None:
        with self.connection() as db:
            db.execute("DELETE FROM objects WHERE reference=?", (reference,))

    def block_owner(self, owner: str) -> None:
        with self.connection() as db:
            db.execute("INSERT OR IGNORE INTO blocked VALUES(?)", (owner,))
            db.execute("DELETE FROM objects WHERE owner=?", (owner,))

    def sweep(self) -> None:
        with self.connection() as db:
            db.execute("DELETE FROM objects WHERE expires<=?", (time.time(),))


class CachedStorage:
    def __init__(self, storage, cache: UploadCache) -> None:
        self.storage, self.cache = storage, cache

    def __getattr__(self, name):
        return getattr(self.storage, name)

    def upload(self, content: bytes, object_key: str, content_type: str) -> str:
        # Storage succeeds before a cache entry becomes visible to workers.
        reference = self.storage.upload(content, object_key, content_type)
        try:
            self.cache.put(reference, content)
        except (OSError, sqlite3.Error):
            logger.warning("step=UPLOAD_CACHE status=UNAVAILABLE")
        return reference

    async def download(self, reference: str) -> bytes:
        try:
            content = await asyncio.to_thread(self.cache.get, reference)
        except (OSError, sqlite3.Error):
            content = None
        logger.info("step=UPLOAD_CACHE hit=%s", content is not None)
        return content if content is not None else await self.storage.download(reference)

    def delete(self, reference: str) -> None:
        self.cache.discard(reference)
        self.storage.delete(reference)

    def delete_owner_cache(self, owner: str) -> None:
        # Do not swallow errors: deletion ACK must wait for cache cleanup too.
        self.cache.block_owner(owner)
