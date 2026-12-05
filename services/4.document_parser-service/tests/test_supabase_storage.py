import asyncio
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from app.storage.object_storage_client import FileSizeError, FileSourceError
from app.storage.supabase_storage_client import StorageError, SupabaseStorageClient


def storage(handler, **kwargs):
    return SupabaseStorageClient("https://project.example", "sb_secret_test", "parser-documents",
                                 kwargs.pop("max_bytes", 1024),
                                 transport=httpx.MockTransport(handler), **kwargs)


def test_private_upload_download_and_idempotent_delete():
    objects = {}
    def handle(request):
        assert request.headers["apikey"] == "sb_secret_test"
        assert "authorization" not in request.headers
        path = request.url.path
        if "/bucket/" in path:
            return httpx.Response(200, json={"public": False})
        if request.method == "POST":
            objects[path] = request.content
            return httpx.Response(200, json={})
        if request.method == "GET":
            return httpx.Response(200, content=objects[path])
        objects.clear()
        return httpx.Response(200, json=[])
    client = storage(handle)
    reference = client.upload(b"%PDF-test", "cv/owner/id/hash.pdf", "application/pdf")
    assert reference == "supabase://parser-documents/cv/owner/id/hash.pdf"
    assert asyncio.run(client.download(reference)) == b"%PDF-test"
    client.delete(reference)
    client.delete(reference)
    assert objects == {}


def test_bucket_readiness_is_cached_for_upload_hot_path():
    calls = []
    def handle(request):
        calls.append(request.url.path)
        if "/bucket/" in request.url.path:
            return httpx.Response(200, json={"public": False})
        return httpx.Response(200, json={})
    client = storage(handle)
    client.upload(b"%PDF-one", "cv/a/b/one.pdf", "application/pdf")
    client.upload(b"%PDF-two", "cv/a/b/two.pdf", "application/pdf")
    assert sum("/bucket/" in path for path in calls) == 1


@pytest.mark.parametrize("reference", [
    "https://evil.example/cv/a", "supabase://other/cv/a", "supabase://parser-documents/cv/../a",
    "supabase://parser-documents/cv/%2e%2e/a", "supabase://parser-documents/cv/a?token=x",
    "supabase://parser-documents/cv//a", "supabase://parser-documents/other/a",
])
def test_untrusted_references_make_no_network_request(reference):
    handler = Mock()
    client = storage(handler)
    with pytest.raises(FileSourceError):
        asyncio.run(client.download(reference))
    with pytest.raises(FileSourceError):
        client.delete(reference)
    handler.assert_not_called()


def test_refuse_public_bucket_before_upload():
    client = storage(lambda request: httpx.Response(200, json={"public": True}))
    with pytest.raises(RuntimeError, match="private"):
        client.upload(b"pdf", "cv/a/b/c.pdf", "application/pdf")


@pytest.mark.parametrize("headers", [{"Content-Length": "100"}, {}])
def test_download_size_limit_with_or_without_length(headers):
    client = storage(lambda request: httpx.Response(200, content=b"x" * 100, headers=headers), max_bytes=10)
    with pytest.raises(FileSizeError):
        asyncio.run(client.download("supabase://parser-documents/cv/a/b/c.pdf"))


def test_timeout_and_provider_errors_do_not_expose_response_body():
    client = storage(lambda request: httpx.Response(503, text="private provider details"))
    with pytest.raises(StorageError) as error:
        asyncio.run(client.download("supabase://parser-documents/cv/a/b/c.pdf"))
    assert error.value.status == 503
    assert "private" not in str(error.value)
    def timeout(request):
        raise httpx.ReadTimeout("timeout")
    with pytest.raises(httpx.ReadTimeout):
        asyncio.run(storage(timeout).download("supabase://parser-documents/cv/a/b/c.pdf"))


def test_legacy_read_delete_routes_to_allowlisted_s3_adapter():
    legacy = Mock(download=AsyncMock(return_value=b"old"))
    handler = Mock()
    client = storage(handler, legacy_storage=lambda: legacy)
    assert asyncio.run(client.download("s3://old/cv/a")) == b"old"
    client.delete("s3://old/cv/a")
    legacy.delete.assert_called_once_with("s3://old/cv/a")
    handler.assert_not_called()


def test_legacy_jwt_key_uses_authorization():
    def handler(request):
        assert request.headers["Authorization"] == "Bearer eyJtest"
        return httpx.Response(200, json={"public": False})
    client = SupabaseStorageClient("https://project.example", "eyJtest", "parser-documents", 100,
                                  transport=httpx.MockTransport(handler))
    client.check_ready()


def test_runtime_defaults_to_supabase_without_s3_credentials(monkeypatch):
    from app import runtime
    from app.core.config import Settings
    settings = Settings(_env_file=None, supabase_url="https://project.example",
                        supabase_secret_key="sb_secret_test", s3_bucket=None)
    monkeypatch.setattr(runtime, "get_settings", lambda: settings)
    runtime.build_storage.cache_clear()
    try:
        assert isinstance(runtime.build_storage(), SupabaseStorageClient)
        assert runtime.build_storage().legacy_storage is None
    finally:
        runtime.build_storage.cache_clear()


def test_upload_schema_blocks_old_rpc_before_writing_supabase(monkeypatch):
    from app.services.document_upload import UploadRepository
    from app.core.config import Settings
    monkeypatch.setattr("app.core.config.get_settings", lambda: Settings(_env_file=None))
    database = Mock()
    database.request.return_value = {"status": "ready", "contractVersion": 1}
    monkeypatch.setattr("app.services.document_upload.get_supabase", lambda: database)
    with pytest.raises(RuntimeError, match="migration 009"):
        UploadRepository().check_schema()
