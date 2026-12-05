from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.api.documents_router import current_user
from app.services.document_upload import DocumentUploadService, UploadRepository
from app.core.supabase import SupabaseError
from app.core.config import Settings


def test_reject_signature_before_upload():
    storage = Mock()
    service = DocumentUploadService(1024, storage, Mock())
    with pytest.raises(ValueError, match="FILE_INVALID"):
        service.upload(b"not a PDF", "fake.pdf", "owner", str(uuid4()))
    storage.upload.assert_not_called()


def test_candidate_cleanup_only_after_confirmed_deduplication():
    storage, repository = Mock(), Mock()
    storage.upload.return_value = "s3://bucket/new"
    repository.register.return_value = {"id": "existing", "version": 1, "file_type": "PDF", "file_url": "s3://bucket/existing"}
    result = DocumentUploadService(1024, storage, repository).upload(b"%PDF-test", "fake.pdf", "owner", str(uuid4()))
    assert result["cvId"] == "existing"
    storage.delete.assert_called_once_with("s3://bucket/new")
    repository.save_filename.assert_called_once_with('existing', 'owner', 'fake.pdf')


def test_supabase_upload_repairs_deduplicated_legacy_s3_row():
    storage, repository = Mock(), Mock()
    storage.upload.return_value = "supabase://parser-documents/cv/owner/upload/hash.pdf"
    repository.register.return_value = {
        "id": "existing", "version": 1, "file_type": "PDF",
        "file_url": "s3://old-bucket/cv/old.pdf",
    }
    result = DocumentUploadService(1024, storage, repository).upload(
        b"%PDF-test", "fake.pdf", "owner", str(uuid4()))
    assert result["cvId"] == "existing"
    repository.replace_legacy_reference.assert_called_once_with(
        "existing", "owner", repository.replace_legacy_reference.call_args.args[2],
        "supabase://parser-documents/cv/owner/upload/hash.pdf")
    storage.delete.assert_not_called()


def test_filename_is_display_metadata_and_never_a_storage_path():
    storage, repository = Mock(), Mock()
    storage.upload.return_value = 's3://bucket/object'
    repository.register.return_value = {'id': 'cv_test', 'version': 1, 'file_type': 'PDF', 'file_url': 's3://bucket/object'}
    DocumentUploadService(1024, storage, repository).upload(b'%PDF-test', 'C:\\private\\CV\nExample.pdf', 'owner', str(uuid4()))
    repository.save_filename.assert_called_once_with('cv_test', 'owner', 'CVExample.pdf')
    assert 'Example' not in storage.upload.call_args.args[1]


def test_ambiguous_metadata_failure_preserves_object():
    storage, repository = Mock(), Mock()
    repository.register.side_effect = RuntimeError("timeout")
    with pytest.raises(RuntimeError):
        DocumentUploadService(1024, storage, repository).upload(b"%PDF-test", "fake.pdf", "owner", str(uuid4()))
    storage.delete.assert_not_called()


def test_upload_requires_user():
    response = TestClient(app).post("/documents?filename=fake.pdf", content=b"%PDF-test",
                                    headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 401


def test_missing_upload_schema_does_not_write_object():
    storage, repository = Mock(), Mock()
    repository.check_schema.side_effect = RuntimeError("migration required")
    with pytest.raises(RuntimeError):
        DocumentUploadService(1024, storage, repository).upload(b"%PDF-test", "fake.pdf", "owner", str(uuid4()))
    storage.upload.assert_not_called()


def test_upload_with_pending_history_migration_still_registers_document(monkeypatch, caplog):
    client, storage = Mock(), Mock()
    def request(method, path, body):
        if path == 'rpc/parser_upload_health':
            return {'status': 'ready', 'contractVersion': 1, 'storageSchemes': ['s3', 'supabase']}
        if path == 'rpc/parser_register_upload':
            return {'id': 'cv_test', 'version': 1, 'file_type': 'PDF', 'file_url': 's3://bucket/object'}
        raise SupabaseError(404, 'PGRST202')
    client.request.side_effect = request
    monkeypatch.setattr('app.services.document_upload.get_supabase', lambda: client)
    storage.upload.return_value = 's3://bucket/object'
    result = DocumentUploadService(1024, storage, UploadRepository()).upload(
        b'%PDF-test', 'private-name.pdf', 'private-owner', str(uuid4()))
    assert result['cvId'] == 'cv_test'
    storage.delete.assert_not_called()
    assert '202610150007_history.sql' in caplog.text
    assert 'private-name' not in caplog.text and 'private-owner' not in caplog.text


@pytest.mark.parametrize('status,code', [(403, '42501'), (503, ''), (404, 'PGRST205'), (400, 'P0002')])
def test_filename_does_not_hide_other_database_errors(monkeypatch, status, code):
    client = Mock()
    client.request.side_effect = SupabaseError(status, code)
    monkeypatch.setattr('app.services.document_upload.get_supabase', lambda: client)
    with pytest.raises(SupabaseError):
        UploadRepository().save_filename('cv_test', 'owner', 'cv.pdf')


def test_http_upload_registers_jwt_owner_and_preserves_raw_body(monkeypatch):
    identity = str(uuid4())
    storage, repository = Mock(), Mock()
    storage.upload.return_value = "s3://bucket/object"
    repository.register.return_value = {"id": "cv_test", "version": 1, "file_type": "PDF", "file_url": "s3://bucket/object"}
    service = DocumentUploadService(1024, storage, repository)
    monkeypatch.setattr("app.services.document_upload.DocumentUploadService", lambda limit: service)
    app.dependency_overrides[current_user] = lambda: "jwt-owner"
    try:
        response = TestClient(app).post("/documents?filename=fake.pdf", content=b"%PDF-test",
            headers={"Idempotency-Key": identity, "Content-Type": "application/octet-stream"})
        assert response.status_code == 201
        assert response.json()["cvId"] == "cv_test"
        assert repository.register.call_args.args[1] == "jwt-owner"
        assert storage.upload.call_args.args[0] == b"%PDF-test"
    finally:
        app.dependency_overrides.clear()


def test_stream_limit_is_enforced_before_storage(monkeypatch):
    app.dependency_overrides[current_user] = lambda: "owner"
    monkeypatch.setattr("app.api.documents_router.get_settings", lambda: Settings(_env_file=None, max_file_size_mb=1))
    try:
        response = TestClient(app).post("/documents?filename=fake.pdf", content=b"x" * (1024 * 1024 + 1),
                                       headers={"Idempotency-Key": str(uuid4())})
        assert response.status_code == 413
    finally:
        app.dependency_overrides.clear()


def test_document_status_does_not_expose_other_task(monkeypatch):
    app.dependency_overrides[current_user] = lambda: "owner"
    store = Mock()
    store.latest.return_value = {"task_id": "old-task"}
    store.pending_workflow.return_value = None
    monkeypatch.setattr("app.api.documents_router.get_job_store", lambda: store)
    try:
        response = TestClient(app).get("/documents/cv?taskId=new-task")
        assert response.status_code == 404
        store.latest.assert_called_once_with("cv", "owner")
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize('previous_job', [None, {"task_id": "old-task", "state": "COMPLETED"}])
def test_document_status_returns_pending_while_parser_job_is_being_created(monkeypatch, previous_job):
    app.dependency_overrides[current_user] = lambda: "owner"
    store = Mock()
    store.latest.return_value = previous_job
    store.pending_workflow.return_value = {"task_id": "new-task", "version": 1}
    monkeypatch.setattr("app.api.documents_router.get_job_store", lambda: store)
    try:
        response = TestClient(app).get("/documents/cv?taskId=new-task")
        assert response.status_code == 200
        assert response.json() == {
            "jobId": None, "taskId": "new-task", "state": "PENDING",
            "documentVersion": 1, "result": None,
        }
        store.pending_workflow.assert_called_once_with("cv", "owner", "new-task")
    finally:
        app.dependency_overrides.clear()
