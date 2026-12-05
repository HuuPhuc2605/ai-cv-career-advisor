import pytest
from pydantic import ValidationError

from app.schemas.events import CvParseFailed, CvParseRequested, ParseFailureReason
from app.core.correlation import request_id
from types import SimpleNamespace
from uuid import UUID


def test_parser_consumer_accepts_gateway_event_aliases_and_preserves_versions():
    event = CvParseRequested.model_validate({
        'taskId': 'task-1',
        'cvId': 'cv-1',
        'fileUrl': 's3://private/cv-1.pdf',
        'fileType': 'pdf',
        'eventId': 'event-1',
        'userId': 'user-1',
        'attempt': 1,
        'documentVersion': 3,
        'schemaVersion': '2.0',
        'documentType': 'cv',
    })

    payload = event.model_dump(by_alias=True)
    assert payload['taskId'] == 'task-1'
    assert payload['documentVersion'] == 3
    assert payload['schemaVersion'] == '2.0'
    assert payload['documentType'] == 'cv'


@pytest.mark.parametrize('file_type', ['txt', 'png', ''])
def test_parser_consumer_rejects_unsupported_file_types(file_type):
    with pytest.raises(ValidationError):
        CvParseRequested.model_validate({
            'taskId': 'task-1', 'cvId': 'cv-1',
            'fileUrl': 's3://private/cv-1', 'fileType': file_type,
        })


def test_parser_provider_failure_uses_stable_reason_enum():
    event = CvParseFailed.model_validate({
        'taskId': 'task-1', 'cvId': 'cv-1',
        'reason': 'LLM_TIMEOUT', 'attempt': 2, 'documentVersion': 3,
    })
    assert event.reason is ParseFailureReason.LLM_TIMEOUT
    assert event.model_dump(by_alias=True)['documentVersion'] == 3


def test_parser_http_correlation_preserves_uuid_or_generates_one():
    incoming = '7cdb8f4f-1b43-4e9c-93f1-f4ce9dca8120'
    assert request_id(SimpleNamespace(headers={'X-Request-Id': incoming})) == incoming
    generated = request_id(SimpleNamespace(headers={}))
    UUID(generated)
