import pytest
from fastapi import HTTPException
from app.core.security import require_service_identity
from app.core.config import Settings


def test_internal_api_fails_closed(monkeypatch):
    monkeypatch.setattr("app.core.security.get_settings", lambda: Settings(_env_file=None))
    with pytest.raises(HTTPException) as error:
        require_service_identity("token")
    assert error.value.status_code == 503


def test_internal_api_requires_matching_identity(monkeypatch):
    monkeypatch.setattr("app.core.security.get_settings",
                        lambda: Settings(_env_file=None, internal_api_token="unit-test-token"))
    for token in (None, "wrong-token"):
        with pytest.raises(HTTPException) as error:
            require_service_identity(token)
        assert error.value.status_code == 401
    require_service_identity("unit-test-token")
