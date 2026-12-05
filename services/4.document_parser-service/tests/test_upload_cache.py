import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import sqlite3
from unittest.mock import AsyncMock, Mock

from app.storage.upload_cache import CachedStorage, UploadCache

OWNER = "11111111-1111-4111-8111-111111111111"


def ref(content=b"pdf", owner=OWNER):
    return f"supabase://parser-documents/cv/{owner}/22222222-2222-4222-8222-222222222222/{hashlib.sha256(content).hexdigest()}.pdf"


def test_api_and_worker_share_bytes_without_downloading(tmp_path):
    underlying = Mock(download=AsyncMock(return_value=b"remote"))
    underlying.upload.return_value = ref()
    api = CachedStorage(underlying, UploadCache(str(tmp_path), 100))
    worker = CachedStorage(underlying, UploadCache(str(tmp_path), 100))
    reference = api.upload(b"pdf", "generated", "application/pdf")
    assert asyncio.run(worker.download(reference)) == b"pdf"
    underlying.download.assert_not_called()
    worker.cache.discard(reference)
    assert asyncio.run(worker.download(reference)) == b"remote"


def test_hash_owner_and_expiry_are_enforced(tmp_path, monkeypatch):
    now = [1000]
    monkeypatch.setattr("app.storage.upload_cache.time.time", lambda: now[0])
    cache = UploadCache(str(tmp_path), 100, ttl=10)
    cache.put(ref(), b"wrong")
    assert cache.get(ref()) is None
    cache.put(ref(), b"pdf")
    assert cache.get(ref(owner="33333333-3333-4333-8333-333333333333")) is None
    assert cache.get(ref()) == b"pdf"
    now[0] = 1011
    cache.sweep()
    assert cache.get(ref()) is None
    with sqlite3.connect(cache.path) as db:
        assert db.execute("SELECT count(*) FROM objects").fetchone()[0] == 0


def test_quota_evicts_old_entries_and_corrupt_cache_falls_back(tmp_path):
    cache = UploadCache(str(tmp_path), 5)
    cache.put(ref(b"aaa"), b"aaa")
    cache.put(ref(b"bbb"), b"bbb")
    assert cache.get(ref(b"aaa")) is None
    assert cache.get(ref(b"bbb")) == b"bbb"
    with sqlite3.connect(cache.path) as db:
        db.execute("UPDATE objects SET data=?", (b"bad",))
    assert cache.get(ref(b"bbb")) is None


def test_deletion_fences_concurrent_and_late_uploads_across_instances(tmp_path):
    api = UploadCache(str(tmp_path), 100)
    deletion = UploadCache(str(tmp_path), 100)
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(api.put, ref(), b"pdf"), pool.submit(deletion.block_owner, OWNER)]
        for future in futures:
            future.result()
    assert api.get(ref()) is None
    api.put(ref(), b"pdf")
    assert deletion.get(ref()) is None


def test_unsafe_reference_is_not_cached_and_storage_failure_has_no_entry(tmp_path):
    cache = UploadCache(str(tmp_path), 100)
    cache.put("https://evil.example/cv", b"pdf")
    assert cache.get("https://evil.example/cv") is None
    underlying = Mock()
    underlying.upload.side_effect = ConnectionError()
    import pytest
    with pytest.raises(ConnectionError):
        CachedStorage(underlying, cache).upload(b"pdf", "generated", "application/pdf")
    assert cache.get(ref()) is None
