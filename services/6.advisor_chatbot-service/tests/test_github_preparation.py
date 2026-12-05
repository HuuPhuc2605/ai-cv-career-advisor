from uuid import uuid4
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from cvision_runtime.backend import PersistenceError
from app.main import create_app
from app.github_client import GithubError
from test_advisor import FakeLLM


@pytest.mark.parametrize('scenario,expected,stale', [
    ('fresh', 201, False), ('changed', 201, True), ('failed', 201, True), ('denied', 409, None),
    ('unlinked', 409, None), ('deleted', 404, None), ('deleted_after', 404, None),
    ('unlinked_after', 409, None), ('generation', 409, None),
])
def test_prepared_job_activation_checks_live_access_head_and_source(monkeypatch, scenario, expected, stale):
    job_id = str(uuid4())
    calls = []
    class Store:
        def __init__(self): self.reads = 0
        def rpc(self, name, **kwargs):
            action = kwargs['p_action']; calls.append(action)
            if action == 'credentials':
                return {'generation': 'connection', 'github_id': 7}
            assert action == 'read'  # activation must never enqueue/resurrect
            self.reads += 1
            if scenario == 'deleted' or (scenario == 'deleted_after' and self.reads > 1):
                raise PersistenceError(404, 'P0002')
            return {'id': job_id, 'cv_revision_id': None, 'state': 'REVIEW',
                    'usable': scenario != 'unlinked' and not (scenario == 'unlinked_after' and self.reads > 1),
                    'connection_generation': 'other' if scenario == 'generation' else 'connection',
                    'generation': 'job-generation', 'repos': [{'repositoryId': 8, 'sha': 'old',
                    'state': 'FAILED' if scenario == 'failed' else 'COMPLETED'}]}
    class Client:
        http = SimpleNamespace(close=lambda: None)
        def verify(self, github_id, repos, **kwargs):
            assert github_id == 7 and repos[0]['repositoryId'] == 8
            if scenario == 'denied': raise GithubError('PERMISSION_REQUIRED')
        def get(self, path, params):
            assert path == '/repositories/8/commits' and params == {'per_page': 1}
            return [{'sha': 'new' if scenario == 'changed' else 'old'}]
    monkeypatch.setattr('app.github_api.GithubConfig', lambda: SimpleNamespace(cipher=lambda: None))
    monkeypatch.setattr('app.github_api.token_client', lambda *_: Client())
    with TestClient(create_app(Store(), FakeLLM(), lambda: 'owner')) as client:
        response = client.post('/github/jobs', json={'id': job_id, 'repositoryIds': [8], 'verifyFresh': True})
    assert response.status_code == expected
    if stale is not None: assert response.json()['stale'] is stale
    assert calls.count('read') == (2 if scenario in ('fresh', 'changed', 'failed', 'deleted_after', 'unlinked_after') else 1)
    assert 'create' not in calls
