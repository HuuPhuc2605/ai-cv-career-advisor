from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from pamqp.commands import Basic
from app.services.job_processor import JobProcessor, MatchCommand
from app.runtime import MatcherRuntime
from app.core.runtime_config import RuntimeSettings
from cvision_runtime.backend import PersistenceError
from test_jd_matching import documents, Encoder
from app.services.jd_matcher import JdMatcher


@pytest.mark.parametrize("enabled,mode,version,outcome", [
    (True, "specific_jd", "v3.1.1", "met"),
    (True, "career_reference", "v3.0.3", "partial"),
    (False, "specific_jd", "v3.0.3", "partial"),
])
def test_rubric_selection_for_experience_without_years(enabled, mode, version, outcome):
    cv, jd = documents("Skills: TypeScript", "Experience with TypeScript", ["TypeScript"])
    store = Mock()
    store.rpc.return_value = {"cv": cv.model_dump(by_alias=True), "jd": jd.model_dump(by_alias=True),
                              "mode": mode}
    JobProcessor(store, JdMatcher(Encoder()), use_v31=enabled).process({"taskId": "test", "attempt": 0})
    result = store.rpc.call_args.kwargs["p_result"]
    assert result["scoreVersion"] == "condition-evidence-" + version
    assert result["requirements"][0]["outcome"] == outcome
    assert result["mode"] == mode


def test_v31_drops_weak_semantic_match_without_qualifying_evidence():
    cv, jd = documents("Built UI components", "React", ["React"])
    matcher = JdMatcher(Encoder([[.84]]))
    assert matcher.match(cv, jd).requirements[0].outcome == "partial"
    result = JobProcessor(Mock(), matcher, use_v31=True).specific_matcher.match(cv, jd)
    assert result.requirements[0].outcome == "not_evidenced"
    assert result.score == 0


def test_attempt_must_be_nonnegative_integer():
    for value in [-1,True,"1"]:
        with pytest.raises(ValueError):
            MatchCommand.model_validate({"taskId":"task_1","attempt":value})


def test_duplicate_claim_does_not_infer_or_finish():
    store=Mock(); store.rpc.return_value=None
    matcher=Mock()
    JobProcessor(store,matcher).process({"taskId":"task_1","attempt":0})
    matcher.match.assert_not_called()
    assert store.rpc.call_count==1


def test_finish_failure_is_not_recorded_as_input_failure():
    cv,jd=documents()
    store=Mock()
    store.rpc.side_effect=[{"cv":cv.model_dump(by_alias=True),"jd":jd.model_dump(by_alias=True)}, PersistenceError(503)]
    with pytest.raises(PersistenceError):
        JobProcessor(store,JdMatcher(Encoder())).process({"taskId":"task_1","attempt":0})
    assert store.rpc.call_count==2
    assert store.rpc.call_args.kwargs['p_error'] is None


@pytest.mark.asyncio
async def test_unconfirmed_publish_never_marks_outbox_delivered():
    store=Mock();store.rows.return_value=[{"id":1,"payload":{"taskId":"task_1"},"routing_key":"matching.completed"}]
    runtime=MatcherRuntime(None,store,None,None)
    runtime.exchange=SimpleNamespace(publish=AsyncMock(return_value=Basic.Nack()))
    with pytest.raises(RuntimeError):
        await runtime.relay_once()
    store.request.assert_not_called()


def test_split_broker_settings_and_copied_parser_exchange():
    settings=RuntimeSettings(_env_file=None,supabase_url="https://example.supabase.co",
        supabase_secret_key="sb_secret_test",spring_rabbitmq_host="localhost",
        spring_rabbitmq_username="user",spring_rabbitmq_password="p/@",spring_rabbitmq_ssl_enabled=False)
    assert "p%2F%40" in settings.rabbitmq_url
    assert settings.matcher_exchange == "career_matching"
