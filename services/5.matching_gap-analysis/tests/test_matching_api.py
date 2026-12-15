from types import SimpleNamespace
from unittest.mock import Mock
from fastapi.testclient import TestClient
from app.jd_main import create_app
from cvision_runtime.backend import PersistenceError


class Runtime:
    def __init__(self):
        self.store=Mock()
        self.ready=True
    async def start(self):
        pass
    async def stop(self):
        pass
    def is_ready(self):
        return self.ready


def test_public_health_private_results_and_catalog():
    runtime=Runtime()
    with TestClient(create_app(lambda:runtime)) as client:
        assert client.get('/health').status_code==200
        assert client.get('/ready').status_code==200
        assert client.get('/matches/task_x').status_code==401
        assert client.get('/careers').status_code==401
        runtime.store.rpc.assert_not_called()
        runtime.ready=False
        assert client.get('/ready').status_code==503


def test_result_always_checks_authenticated_owner_and_hides_cross_owner():
    runtime=Runtime()
    runtime.store.rpc.side_effect=PersistenceError(400,'P0002')
    with TestClient(create_app(lambda:runtime,identity=lambda:'owner_x')) as client:
        response=client.get('/matches/task_x?userId=other')
        assert response.status_code==404
        runtime.store.rpc.assert_called_once_with('matcher_jd_read',p_task_id='task_x',p_user_id='owner_x')


def test_comparison_read_is_owner_bound():
    runtime = Runtime()
    runtime.store.rpc.return_value = {'comparisonId': 'cmp_x', 'state': 'RUNNING', 'items': []}
    with TestClient(create_app(lambda: runtime, identity=lambda: 'owner_x')) as client:
        response = client.get('/comparisons/cmp_x?userId=other')
        assert response.status_code == 200
        runtime.store.rpc.assert_called_once_with(
            'workflow_comparison_read', p_comparison_id='cmp_x', p_user_id='owner_x')


def test_history_is_owner_bound_and_validates_cursor_and_filters():
    runtime = Runtime()
    runtime.store.rpc.return_value = {'items': [], 'next': None}
    with TestClient(create_app(lambda: runtime, identity=lambda: 'owner_x')) as client:
        assert client.get('/matches?mode=specific_jd&userId=other').json() == {'items': [], 'nextCursor': None}
        runtime.store.rpc.assert_called_with('matcher_history', p_user_id='owner_x', p_args={'limit': 20, 'mode': 'specific_jd'})
        assert client.get('/matches?cursor=invalid').status_code == 400
        assert client.get('/matches?limit=51').status_code == 422
        assert client.get('/matches?mode=invalid').status_code == 422
        runtime.store.rpc.return_value = {'taskId': 'task_old'}
        assert client.get('/matches/task_old/history').json() == {'taskId': 'task_old'}
        runtime.store.rpc.assert_called_with('matcher_history', p_user_id='owner_x', p_args={'taskId': 'task_old'})
