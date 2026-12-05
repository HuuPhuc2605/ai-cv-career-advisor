import hashlib
import hmac
import time
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.builder_evidence_api import attach_builder_evidence


def test_evidence_internal_assertion_account_and_online_permission(monkeypatch):
    key='synthetic-builder-key-with-32-characters'
    monkeypatch.setenv('CV_BUILDER_INTERNAL_KEY',key)
    user='11111111-1111-4111-8111-111111111111';job='22222222-2222-4222-8222-222222222222'
    class Store:
        blocked=False
        def rpc(self,name,**args):
            if name=='user_access':return {'blocked':self.blocked}
            assert name=='advisor_builder_evidence'
            return {'jobId':job,'repos':[{'repositoryId':8,'state':'COMPLETED'}]}
    store=Store();verified=[];app=FastAPI();app.state.github_store=store
    def access(uid,repos,include_repositories=False):
        verified.append((uid,repos));return SimpleNamespace(http=SimpleNamespace(close=lambda:None)),{'github_id':7},{8:{'repositoryId':8}}
    attach_builder_evidence(app,access)
    def headers(timestamp):
        value=str(timestamp);sig=hmac.new(key.encode(),f'cv-builder:{user}:{job}:{value}'.encode(),hashlib.sha256).hexdigest()
        return {'X-CV-Builder-Assertion':value+':'+sig}
    with TestClient(app) as client:
        body={'userId':user,'jobId':job};path='/internal/cv-builder/evidence'
        assert client.post(path,json=body).status_code==401
        assert client.post(path,json=body,headers=headers(int(time.time())-60)).status_code==401
        assert client.post(path,json=body,headers=headers(int(time.time()))).status_code==200
        assert verified==[(user,[{'repositoryId':8}])]
        store.blocked=True
        assert client.post(path,json=body,headers=headers(int(time.time()))).status_code==403


def test_evidence_expired_connection_is_actionable_conflict(monkeypatch):
    key='synthetic-builder-key-with-32-characters'
    monkeypatch.setenv('CV_BUILDER_INTERNAL_KEY',key)
    user='11111111-1111-4111-8111-111111111111';job='22222222-2222-4222-8222-222222222222'
    class Store:
        def rpc(self,name,**args):
            if name=='user_access':return {'blocked':False}
            from cvision_runtime.backend import PersistenceError
            raise PersistenceError(404,'P0002')
    app=FastAPI();app.state.github_store=Store()
    attach_builder_evidence(app,lambda *_args,**_kwargs: None)
    timestamp=str(int(time.time()))
    signature=hmac.new(key.encode(),f'cv-builder:{user}:{job}:{timestamp}'.encode(),hashlib.sha256).hexdigest()
    with TestClient(app) as client:
        response=client.post('/internal/cv-builder/evidence',json={'userId':user,'jobId':job},
                             headers={'X-CV-Builder-Assertion':timestamp+':'+signature})
    assert response.status_code==409
    assert 'reconnect GitHub' in response.json()['detail']
