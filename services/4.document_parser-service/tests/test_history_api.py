from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.api.documents_router import current_user
from app.core.supabase import SupabaseError


@pytest.fixture
def history(monkeypatch):
    store = Mock()
    monkeypatch.setattr('app.api.history_router.get_supabase', lambda: store)
    app.dependency_overrides[current_user] = lambda: 'jwt-owner'
    yield TestClient(app), store
    app.dependency_overrides.clear()


def test_history_cursor_is_scoped_to_jwt_owner_and_roundtrips(history):
    client, store = history
    store.request.return_value = {'items': [], 'next': {'time': '2026-10-15T10:00:00+00:00', 'id': 'cv_1'}}
    result = client.get('/documents?type=cv&q=report&userId=other&limit=1')
    assert result.status_code == 200
    args = store.request.call_args.args[2]
    assert args['p_user_id'] == 'jwt-owner' and args['p_args']['type'] == 'cv'
    cursor = result.json()['nextCursor']
    client.get('/documents', params={'cursor': cursor})
    assert store.request.call_args.args[2]['p_args']['cursorId'] == 'cv_1'
    before = store.request.call_count
    assert client.get('/documents?cursor=invalid').status_code == 400
    assert client.get('/documents?limit=100').status_code == 422
    assert store.request.call_count == before


@pytest.mark.parametrize('path,operation', [('/documents/cv_a/extractions/job_old', 'extraction'),
    ('/documents/revisions/rev_old', 'revision'), ('/documents/cv_a/extractions', 'extractions')])
def test_exact_history_read_does_not_use_latest_or_dispatch(history, path, operation):
    client, store = history
    store.request.return_value = {'items': [], 'next': None}
    assert client.get(path).status_code == 200
    assert store.request.call_args.args[2]['p_args']['operation'] == operation
    assert store.request.call_args.args[2]['p_user_id'] == 'jwt-owner'


def test_history_hides_other_owner_and_provider_errors(history):
    client, store = history
    store.request.side_effect = SupabaseError(400, 'P0002')
    assert client.get('/documents/cv_other/extractions/job').status_code == 404
    store.request.side_effect = SupabaseError(404, 'PGRST202')
    assert client.get('/documents').status_code == 503


def test_history_requires_authentication():
    assert TestClient(app).get('/documents').status_code == 401
