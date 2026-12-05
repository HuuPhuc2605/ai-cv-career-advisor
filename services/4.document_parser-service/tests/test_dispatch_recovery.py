from unittest.mock import Mock, AsyncMock
import json
import httpx
import pytest

from app.services.job_dispatcher import JobDispatcher
from app.core.supabase import SupabaseClient
from app.repositories.supabase_repositories import SupabaseJobStore, SupabaseSkillCatalogRepository


@pytest.mark.asyncio
async def test_confirmed_channel_dispatch_is_consumable_celery_v2_and_deduplicated():
    from types import SimpleNamespace
    from app.workers.parse_worker import process_job
    publish = AsyncMock()
    channel = SimpleNamespace(default_exchange=SimpleNamespace(publish=publish))
    dispatcher = JobDispatcher()
    assert await dispatcher.dispatch_on_channel("job", channel, "document-parser.jobs")
    assert not await dispatcher.dispatch_on_channel("job", channel, "document-parser.jobs")
    message = publish.call_args.args[0]
    assert message.headers["task"] == process_job.name
    assert message.headers["id"] == message.correlation_id == "job"
    assert json.loads(message.body)[:2] == [["job"], {}]
    assert message.content_type == "application/json"
    assert message.delivery_mode == 2
    assert publish.call_args.kwargs == {"routing_key":"document-parser.jobs", "mandatory":True}


@pytest.mark.asyncio
async def test_channel_failure_and_cancellation_release_dispatch_reservation():
    import asyncio
    from types import SimpleNamespace
    dispatcher = JobDispatcher()
    publish = AsyncMock(side_effect=[ConnectionError(), asyncio.CancelledError(), None])
    channel = SimpleNamespace(default_exchange=SimpleNamespace(publish=publish))
    for error in [ConnectionError, asyncio.CancelledError]:
        with pytest.raises(error):
            await dispatcher.dispatch_on_channel("job", channel, "queue")
        assert "job" not in dispatcher.pending
    assert await dispatcher.dispatch_on_channel("job", channel, "queue")


def test_dispatch_suppresses_duplicates_but_recovers_after_expiry(monkeypatch):
    from app.workers.parse_worker import process_job
    publish = Mock()
    monkeypatch.setattr(process_job, "apply_async", publish)
    clock = [0.0]
    dispatcher = JobDispatcher(interval=60, clock=lambda: clock[0])
    assert dispatcher.dispatch("job")
    assert not dispatcher.dispatch("job")
    clock[0] = 61
    assert dispatcher.dispatch("job")
    assert publish.call_count == 2
    publish.assert_called_with(args=["job"], task_id="job")


def test_dispatch_failure_does_not_suppress_retry(monkeypatch):
    from app.workers.parse_worker import process_job
    publish = Mock(side_effect=[ConnectionError(), None])
    monkeypatch.setattr(process_job, "apply_async", publish)
    dispatcher = JobDispatcher()
    with pytest.raises(ConnectionError):
        dispatcher.dispatch("job")
    assert dispatcher.dispatch("job")


def test_recovery_starts_from_active_workflows_and_filters_old_attempts():
    requests = []
    def handler(request):
        requests.append(request)
        if request.url.path.endswith("workflows"):
            assert request.url.params["current_state"] == "eq.PARSING"
            return httpx.Response(200, json=[{"id": "t", "current_state": "PARSING",
                "retry_count": 1, "started_at": "2026-10-12T00:00:00Z", "deleted_at": None}])
        assert "state.eq.PENDING" in request.url.params["or"]
        return httpx.Response(200, json=[
            {"id": "old", "task_id": "t", "attempt": 0, "created_at": "2026-10-12T00:00:01Z"},
            {"id": "previous", "task_id": "t", "attempt": 1, "created_at": "2026-10-11T00:00:00Z"},
            {"id": "valid", "task_id": "t", "attempt": 1, "created_at": "2026-10-12T00:00:01Z"}])
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    assert SupabaseJobStore(client).recoverable() == ["valid"]
    assert len(requests) == 2


def test_recovery_with_no_active_workflow_never_queries_or_dispatches_jobs():
    def handler(request):
        assert request.url.path.endswith("workflows")
        return httpx.Response(200, json=[])
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    assert SupabaseJobStore(client).recoverable() == []


def test_catalog_fallback_matches_legacy_order_and_preserves_unknown():
    def handler(request):
        if request.method == "POST":
            return httpx.Response(404, json={"code": "PGRST202"})
        assert request.url.path.endswith("skills")
        return httpx.Response(200, json=[{"id": "1", "name": " Python "},
                                         {"id": "2", "name": "PYTHON"}])
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    assert SupabaseSkillCatalogRepository(client).find_many(["python", "unknown"]) == {"python": " Python "}


def test_catalog_snapshot_reuses_across_jobs_expires_and_isolates_clients(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("app.repositories.supabase_repositories.time.monotonic", lambda: clock[0])
    reads = []
    def handler(request):
        if request.method == "POST":
            return httpx.Response(404, json={"code":"PGRST202"})
        reads.append(request)
        return httpx.Response(200, json=[{"id":"1","name":"Python"}])
    client = SupabaseClient("https://one.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    assert SupabaseSkillCatalogRepository(client).find_many(["python"]) == {"python":"Python"}
    assert SupabaseSkillCatalogRepository(client).find_many(["unknown"]) == {}
    assert len(reads) == 1
    clock[0] = 131.0
    assert SupabaseSkillCatalogRepository(client).find_many(["python"]) == {"python":"Python"}
    assert len(reads) == 1
    clock[0] = 399.0
    assert SupabaseSkillCatalogRepository(client).find_many(["python"]) == {"python":"Python"}
    assert len(reads) == 1
    clock[0] = 400.0
    assert SupabaseSkillCatalogRepository(client).find_many(["python"]) == {"python":"Python"}
    assert len(reads) == 2
    other = SupabaseClient("https://two.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    SupabaseSkillCatalogRepository(other).find_many(["python"])
    assert len(reads) == 3


@pytest.mark.parametrize("lease_valid", [True, False])
def test_worker_schedules_retry_only_after_durable_retry_commit(monkeypatch, lease_valid):
    from app import runtime
    from app.workers import parse_worker
    from app.services import document_processor
    store = Mock()
    store.claim.return_value = {"id": "job", "lease_token": "lease", "failures": 0,
        "request": {"taskId": "t", "cvId": "c", "fileUrl": "s3://b/k", "fileType": "pdf"}}
    store.retry_later.return_value = lease_valid
    monkeypatch.setattr(runtime, "get_job_store", lambda: store)
    monkeypatch.setattr(runtime, "build_pipeline", lambda: object())
    monkeypatch.setattr(document_processor, "process_document", Mock(
        side_effect=document_processor.ProcessingFailure("LLM_UNAVAILABLE", True, http_status=429)))
    publish = Mock()
    monkeypatch.setattr(parse_worker.process_job, "apply_async", publish)
    parse_worker.process_job.run("job")
    store.retry_later.assert_called_once_with(store.claim.return_value, 5)
    store.finish.assert_not_called()
    if lease_valid:
        publish.assert_called_once_with(args=["job"], countdown=5, task_id="job")
    else:
        publish.assert_not_called()


def test_terminal_workflow_reconciles_only_old_job_then_reads_fresh_state():
    reads = [0]
    def handler(request):
        if request.url.path.endswith("parser_operation"):
            reads[0] += 1
            return httpx.Response(200, json={"id": "old", "task_id": "t", "user_id": "owner",
                "state": "PENDING" if reads[0] == 1 else "CANCELLED"})
        if request.method == "PATCH":
            assert request.url.params["id"] == "eq.old"
            assert request.url.params["state"] == "in.(PENDING,RUNNING)"
            assert request.url.params["created_at"] == "lte.2026-10-12T01:00:00Z"
            return httpx.Response(204)
        assert request.url.params["user_id"] == "eq.owner"
        return httpx.Response(200, json=[{"current_state": "FAILED", "updated_at": "2026-10-12T01:00:00Z"}])
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    assert SupabaseJobStore(client).latest("cv", "owner")["state"] == "CANCELLED"
