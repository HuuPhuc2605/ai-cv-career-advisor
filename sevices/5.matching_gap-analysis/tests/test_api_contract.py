import pytest
from pydantic import ValidationError

from app.schemas.matching import CareerMatched, MatchFailed, MatchRequested
from app.core.correlation import request_id
from types import SimpleNamespace
from uuid import UUID


def test_matcher_consumer_accepts_workflow_command_aliases():
    command = MatchRequested.model_validate({'taskId': 'task-1', 'userId': 'user-1'})
    assert command.model_dump(by_alias=True) == {'taskId': 'task-1', 'userId': 'user-1'}


def test_matcher_provider_emits_result_shapes_for_workflow():
    result = CareerMatched.model_validate({
        'taskId': 'task-1',
        'recommendations': [{'careerId': 'frontend', 'title': 'Frontend', 'score': 82.5, 'rank': 1}],
        'gaps': [{'careerId': 'frontend', 'skillId': 'react', 'skillName': 'React',
                  'currentLevel': 'basic', 'requiredLevel': 'intermediate', 'priority': 1}],
    })
    assert result.model_dump(by_alias=True)['taskId'] == 'task-1'
    assert result.recommendations[0].career_id == 'frontend'


def test_matcher_failure_requires_owner_and_reason_for_retry_contract():
    with pytest.raises(ValidationError):
        MatchFailed.model_validate({'taskId': 'task-1', 'reason': 'MATCH_TIMEOUT', 'message': 'retry'})
    event = MatchFailed.model_validate({'taskId': 'task-1', 'userId': 'user-1',
                                        'reason': 'MATCH_TIMEOUT', 'message': 'retry'})
    assert event.model_dump(by_alias=True)['userId'] == 'user-1'


def test_matcher_http_correlation_preserves_uuid_or_generates_one():
    incoming = '7cdb8f4f-1b43-4e9c-93f1-f4ce9dca8120'
    assert request_id(SimpleNamespace(headers={'X-Request-Id': incoming})) == incoming
    generated = request_id(SimpleNamespace(headers={}))
    UUID(generated)
