import json
import httpx
import pytest
from app.core.supabase import SupabaseClient, SupabaseError
from app.repositories.supabase_repositories import SupabaseJobStore, SupabaseSkillCatalogRepository
from app.schemas.events import CvParseRequested


def client(handler, key="sb_secret_unit_test_only"):
    return SupabaseClient("https://project.example", key, transport=httpx.MockTransport(handler))


def test_backend_key_is_apikey_not_bearer_and_rpc_is_one_request():
    requests = []
    def handler(request):
        requests.append(request)
        assert request.headers["apikey"] == "sb_secret_unit_test_only"
        assert "authorization" not in request.headers
        assert request.url.path == "/rest/v1/rpc/parser_operation"
        return httpx.Response(200, json=True)
    store = SupabaseJobStore(client(handler))
    job = {"id": "job", "lease_token": "lease"}
    assert store.finish(job, {"extractedData": {"skills": ["Python"]}}, "cv.parsed", True)
    assert len(requests) == 1
    body = json.loads(requests[0].content)
    assert body["p_operation"] == "finish"
    assert body["p_args"]["save_analysis"] is True
    assert body["p_args"]["token"] == "lease"


@pytest.mark.parametrize("payload", [True, {"status": "ready"}, {"status": "ready", "contractVersion": 1}])
def test_old_or_malformed_rpc_health_cannot_make_runtime_ready(payload):
    store = SupabaseJobStore(client(lambda _: httpx.Response(200, json=payload)))
    with pytest.raises(RuntimeError):
        store.check_schema()


def test_consistency_rpc_health_is_accepted():
    store = SupabaseJobStore(client(lambda _: httpx.Response(200, json={"status": "ready", "contractVersion": 2})))
    store.check_schema()


def test_legacy_service_role_jwt_sets_bearer():
    def handler(request):
        assert request.headers["Authorization"] == "Bearer eyJunit-test"
        return httpx.Response(200, json=[])
    assert client(handler, "eyJunit-test").rows("skills") == []


@pytest.mark.parametrize("url,key", [
    ("http://project.example", "sb_secret_test"),
    ("https://user:password@project.example", "sb_secret_test"),
    ("https://project.example/path", "sb_secret_test"),
    ("https://project.example", "sb_publishable_test"),
])
def test_invalid_backend_config_rejected(url, key):
    with pytest.raises(ValueError):
        SupabaseClient(url, key)


def test_http_error_does_not_expose_response_or_credentials():
    secret = "private provider message and signed URL"
    store = client(lambda _: httpx.Response(401, json={"message": secret, "code": "bad-key"}))
    with pytest.raises(SupabaseError) as error:
        store.rpc("health", {})
    assert secret not in str(error.value)
    assert "sb_secret" not in str(error.value)
    assert error.value.status == 401


@pytest.mark.parametrize("code,error", [("42501", PermissionError), ("P0002", LookupError),
                                        ("23505", ValueError)])
def test_rpc_errors_map_to_domain_without_provider_body(code, error):
    store = SupabaseJobStore(client(lambda _: httpx.Response(400, json={"code": code, "message": "sensitive"})))
    with pytest.raises(error):
        store.call("confirm")


def test_accept_preserves_explicit_revision_and_attempt():
    def handler(request):
        if request.method == "GET":
            assert request.url.path == "/rest/v1/cvs"
            return httpx.Response(200, json=[{"document_type": "jd"}])
        body = json.loads(request.content)
        assert body["p_operation"] == "accept"
        assert body["p_args"]["explicit_version"] is True
        assert body["p_args"]["request"]["attempt"] == 2
        assert body["p_args"]["request"]["documentType"] == "jd"
        return httpx.Response(200, json="job-id")
    store = SupabaseJobStore(client(handler))
    event = CvParseRequested(taskId="t", cvId="c", fileUrl="s3://b/k", fileType="pdf",
                            attempt=2, documentVersion=3)
    assert store.accept(event) == "job-id"


def test_pending_workflow_is_owner_and_task_bound():
    requests = []
    def handler(request):
        requests.append(str(request.url))
        if request.url.path.endswith("/cvs"):
            return httpx.Response(200, json=[{"id": "cv", "version": 3}])
        return httpx.Response(200, json=[{"id": "task", "current_state": "PENDING"}])
    store = SupabaseJobStore(client(handler))
    assert store.pending_workflow("cv", "owner", "task") == {"task_id": "task", "version": 3}
    assert "user_id=eq.owner" in requests[0]
    assert "cv_id=eq.cv" in requests[1]
    assert "current_state=eq." not in requests[1]


def test_revision_replay_recovers_committed_id_and_rejects_changed_content():
    saved = {}
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[saved])
        body = json.loads(request.content)["p_args"]
        if saved:
            return httpx.Response(400, json={"code": "23505"})
        saved.update(id=body["revision_id"], parent_id=body["parent_id"], data=body["data"])
        return httpx.Response(200, json=body["revision_id"])
    store = SupabaseJobStore(client(handler))
    revision = store.revise("c", "owner", "job", {"skills": ["Python"]}, request_id="same-request")
    assert store.revise("c", "owner", "job", {"skills": ["Python"]}, request_id="same-request") == revision
    with pytest.raises(ValueError):
        store.revise("c", "owner", "job", {"skills": ["React"]}, request_id="same-request")


def test_skill_lookup_does_not_use_missing_normalized_name_column():
    def handler(request):
        body = json.loads(request.content)
        assert body == {"p_operation": "skill", "p_args": {"name": "python"}}
        return httpx.Response(200, json="Python")
    assert SupabaseSkillCatalogRepository(client(handler)).find_canonical("python") == "Python"


def test_outbox_is_marked_only_after_publish_success():
    calls = []
    def handler(request):
        body = json.loads(request.content)
        calls.append(body["p_operation"])
        return httpx.Response(200, json={"id": "j", "routing_key": "cv.parsed", "payload": {"eventId": "j"}})
    class Publisher:
        def publish(self, *args):
            raise ConnectionError("broker unavailable")
    with pytest.raises(ConnectionError):
        SupabaseJobStore(client(handler)).relay(Publisher())
    assert calls == ["outbox_claim"]


def test_runtime_pipeline_requires_supabase_not_database_url(monkeypatch):
    from app.core.config import Settings
    from app import runtime
    settings = Settings(_env_file=None, database_url=None, supabase_url="https://project.example",
        supabase_secret_key="sb_secret_test", rabbitmq_url="amqp://test", s3_bucket="bucket", llm_api_key="test")
    monkeypatch.setattr(runtime, "get_settings", lambda: settings)
    monkeypatch.setattr(runtime, "build_storage", lambda: object())
    monkeypatch.setattr(runtime, "SupabaseSkillCatalogRepository", lambda: type("Catalog", (), {"find_canonical": lambda self, value: None})())
    monkeypatch.setattr(runtime, "SupabaseParserRepository", lambda: object())
    assert runtime.build_pipeline() is not None
