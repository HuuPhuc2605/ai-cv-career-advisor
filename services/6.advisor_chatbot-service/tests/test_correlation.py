from types import SimpleNamespace
from uuid import UUID

from app.correlation import request_id


def test_advisor_correlation_preserves_valid_uuid():
    value = '7cdb8f4f-1b43-4e9c-93f1-f4ce9dca8120'
    assert request_id(SimpleNamespace(headers={'X-Request-Id': value})) == value


def test_advisor_correlation_generates_uuid_when_missing_or_invalid():
    UUID(request_id(SimpleNamespace(headers={})))
    UUID(request_id(SimpleNamespace(headers={'X-Request-Id': 'invalid'})))
