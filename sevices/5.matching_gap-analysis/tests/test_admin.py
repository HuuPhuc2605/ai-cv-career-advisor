from contextlib import asynccontextmanager
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from app.jd_main import create_app
from app.admin_api import CatalogPayload
from cvision_runtime.backend import PersistenceError


def payload():
    return {'careerId':'backend','title':'Backend','sourceKind':'catalog','language':'en',
            'sourceUri':'https://example.invalid/source','collectedAt':'2026-10-01T00:00:00Z','level':'intern',
            'requirements':[{'description':'Python','skillId':'python','relationType':'ESSENTIAL'}]}


def test_payload_rejects_unsafe_source_and_future_collection():
    for changes in ({'sourceUri':'http://example.invalid'}, {'sourceUri':'https://user:secret@example.invalid'},
                    {'collectedAt':'2099-01-01T00:00:00Z'}, {'requirements':[]}):
        with pytest.raises(ValueError):
            CatalogPayload.model_validate({**payload(),**changes})


def test_admin_api_rechecks_actor_builds_evidence_and_rejects_csrf():
    calls=[]
    class Store:
        def rpc(self,name,**args):
            calls.append((name,args))
            return {'id':'draft','status':'draft'}
        def rows(self,*args,**kwargs):
            return [{'id':'python','name':'Python','admin_disabled':False}]
    runtime=SimpleNamespace(store=Store())
    async def start(): pass
    runtime.start=start;runtime.stop=start
    app=create_app(lambda:runtime,identity=lambda:'11111111-1111-4111-8111-111111111111')
    with TestClient(app) as client:
        body={'payload':payload(),'reason':'Review'}
        assert client.post('/admin/catalog',json=body).status_code==403
        result=client.post('/admin/catalog',json=body,headers={'X-CSRF-Protection':'1'})
        assert result.status_code==201
        name,args=calls[-1]
        assert name=='matcher_admin' and args['p_actor'].startswith('11111111')
        data=args['p_args']['data']
        assert data['requirements'][0]['description']=='Python required'
        assert data['requirements'][0]['evidence'][0]['quote'] in data['sourceSegments'][0]['text']
        assert client.get('/admin/catalog?limit=51').status_code==422
    def deny(*args,**kwargs): raise PersistenceError(403,'42501')
    runtime.store.rpc=deny
    with TestClient(app) as client:
        assert client.get('/admin/catalog').status_code==403
