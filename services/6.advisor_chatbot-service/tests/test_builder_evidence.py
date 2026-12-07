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


def test_project_evidence_returns_locations_and_rule_purposes_without_live_github(monkeypatch):
    key='synthetic-builder-key-with-32-characters'
    monkeypatch.setenv('CV_BUILDER_INTERNAL_KEY',key)
    user='11111111-1111-4111-8111-111111111111';job='22222222-2222-4222-8222-222222222222'
    class Store:
        blocked=False
        def rpc(self,name,**args):
            if name=='user_access':return {'blocked':self.blocked}
            assert name=='advisor_builder_project_evidence'
            return {'jobId':job,'repos':[
                {'repositoryId':8,'name':'org/shop','sha':'a'*40,'state':'COMPLETED','project':{'description':'Shop'},
                 'applications':{'rabbitmq':{'role':'messaging','areas':[{'name':'order','evidence':[{'kind':'broker','path':'a.java','detail':'order.q'}]},
                                                                       {'name':'Not A Name','evidence':[]}]},
                                 'redis':{'role':'database','areas':[{'name':'cart','evidence':[]}]},
                                 'docker':{'role':'ui','areas':[{'name':'x','evidence':[]}]}},'findings':[
                    {'id':'f1','skill':'fastapi','level':'contribution','path':'app/routes.py',
                     'locations':[{'path':'app/routes.py','level':'contribution','features':['api','database']}]},
                    # Older job: one path per skill, no locations; features come from co-located findings.
                    {'id':'f2','skill':'redis','level':'implementation','path':'app/cache.py'},
                    {'id':'f3','skill':'caching','level':'implementation','path':'app/cache.py'},
                    {'id':'f4','skill':'pytest','level':'technology','path':'requirements.txt'}]},
                {'repositoryId':9,'state':'FAILED','findings':[]}]}
    store=Store();app=FastAPI();app.state.github_store=store
    def access(*_args,**_kwargs):raise AssertionError('no live GitHub call')
    attach_builder_evidence(app,access)
    timestamp=str(int(time.time()))
    signature=hmac.new(key.encode(),f'cv-builder:{user}:{job}:{timestamp}'.encode(),hashlib.sha256).hexdigest()
    path='/internal/cv-builder/project-evidence';body={'userId':user,'jobId':job}
    with TestClient(app) as client:
        assert client.post(path,json=body).status_code==401
        value=client.post(path,json=body,headers={'X-CV-Builder-Assertion':timestamp+':'+signature}).json()
        store.blocked=True
        assert client.post(path,json=body,headers={'X-CV-Builder-Assertion':timestamp+':'+signature}).status_code==403
    [repo]=value['repos']
    assert repo['name']=='org/shop' and repo['project']=={'description':'Shop'}
    found={f['skill']:f for f in repo['findings']}
    assert found['fastapi']['purposes']==['api','database']
    assert found['redis']['locations']==[{'path':'app/cache.py','level':'implementation','features':['caching']}]
    assert found['redis']['purposes']==['caching']
    assert found['pytest']['purposes']==['dependency_declared']
    assert found['caching']['purposes']==['caching']
    # Only known skill/role pairs and normalized names pass through to the Builder.
    assert repo['applications']=={'rabbitmq':{'role':'messaging','areas':[{'name':'order','evidence':[{'kind':'broker','path':'a.java','detail':'order.q'}]}]}}
