import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from cvision_runtime.backend import PersistenceError


def test_bootstrap_batches_metadata_and_cache_hit_skips_db_but_not_identity():
    class Store:
        calls=0
        def rpc(self,name,**args):
            self.calls+=1
            if name=='advisor_github' and args['p_action']=='status':return {'connected':False}
            return {'items':[]}
    class Cache:
        data={}
        def get(self,user):return self.data.get(user)
        def put(self,user,value):self.data[user]=value
        def close(self):pass
    identity_calls=[]
    def identity():identity_calls.append(1);return 'owner'
    store=Store()
    with TestClient(create_app(store,object(),object(),identity)) as client:
        client.app.state.cache=Cache()
        first=client.get('/cv-builder/bootstrap')
        assert first.status_code==200 and store.calls==4
        assert client.get('/cv-builder/bootstrap').json()==first.json()
        assert store.calls==4 and len(identity_calls)==2


def test_builder_persistence_failure_reports_action_and_missing_migration(caplog):
    class Store:
        def rpc(self,name,**args):raise PersistenceError(404,'PGRST202')
    with TestClient(create_app(Store(),object(),object(),lambda:'owner')) as client:
        response=client.get('/cv-builder/drafts')
    assert response.status_code==503
    assert 'PGRST202' in response.json()['detail']
    assert 'action=list' in caplog.text and 'code=PGRST202' in caplog.text


def test_draft_list_includes_target_position_after_owner_check():
    from uuid import uuid4
    draft_id=str(uuid4())
    class Store:
        def rpc(self,name,**args):
            assert name=='cv_builder_draft_list' and args=={'p_user':'owner'}
            return {'items':[{'id':draft_id,'name':'Nguyen An','targetRole':'Frontend Intern'}]}
    with TestClient(create_app(Store(),object(),object(),lambda:'owner')) as client:
        response=client.get('/cv-builder/drafts')
    assert response.status_code==200
    assert response.json()['items'][0]['targetRole']=='Frontend Intern'


def test_job_status_falls_back_to_owner_scoped_operation_when_status_rpc_is_missing(caplog):
    from uuid import uuid4
    job_id=str(uuid4())
    class LegacyStatusStore:
        def rpc(self,name,**args):
            if name=='cv_builder_job_status':raise PersistenceError(404,'PGRST202')
            assert name=='cv_builder_operation'
            assert args['p_action']=='job' and args['p_args']=={'id':job_id}
            return {'id':job_id,'state':'RUNNING','kind':'generate','input_version':4,
                    'error_code':None,'input':{'private':'excluded'},'object_key':'private/key'}
    with TestClient(create_app(LegacyStatusStore(),object(),object(),lambda:'owner')) as client:
        response=client.get(f'/cv-builder/jobs/{job_id}/status')
    assert response.status_code==200
    assert response.json()=={'id':job_id,'state':'RUNNING','kind':'generate','input_version':4,'error_code':None}
    assert 'PGRST202' in caplog.text


def test_approve_sql_version_conflict_returns_409_not_persistence_503(monkeypatch):
    from uuid import uuid4
    draft_id=str(uuid4())
    draft={'id':draft_id,'version':1,'source':{'repos':[]},'cv':None,
           'profile':{'name':'An','contact':'an@example.invalid','targetRole':'Intern','education':'University','language':'vi','projects':''},
           'selections':[],'sections':[{'id':'profile','title':'Profile','content':'An','citations':['user:name']}]}
    monkeypatch.setenv('CV_BUILDER_MODEL','test-model')
    class ConflictStore:
        def rpc(self,name,**args):
            if name=='cv_builder_check_source':return None
            action=args['p_action']
            if action=='read':return draft
            if action=='approve':raise PersistenceError(409,'22023')
            raise AssertionError((name,action))
    with TestClient(create_app(ConflictStore(),object(),object(),lambda:'owner')) as client:
        response=client.post(f'/cv-builder/drafts/{draft_id}/approve',json={'expectedVersion':1})
    assert response.status_code==409
    assert 'Reload the draft' in response.json()['detail']


@pytest.mark.parametrize('section_id,expected_status', [('repo-project-8', 200), ('generated-result', 422)])
def test_approve_owner_project_numbers_without_relaxing_generated_claims(monkeypatch, section_id, expected_status):
    from uuid import uuid4
    draft_id = str(uuid4())
    draft = {'id': draft_id, 'version': 2, 'source': {'repos': [{'repositoryId': 8,
        'findings': [{'id': 'python', 'skill': 'python', 'level': 'implementation'}]}]}, 'cv': None,
        'profile': {'name': 'Synthetic', 'targetRole': 'Intern'},
        'selections': [{'id': 'python', 'role': 'mine'}],
        'sections': [{'id': section_id, 'title': 'Project', 'content': 'demo/project-2026',
                      'citations': ['github:python']}]}
    monkeypatch.setenv('CV_BUILDER_MODEL', 'test-model')
    approvals = []
    class Store:
        def rpc(self, name, **args):
            if name == 'cv_builder_check_source':
                return None
            if args['p_action'] == 'read':
                return draft
            assert args['p_action'] == 'approve'
            approvals.append(args['p_args'])
            return {**draft, 'approved_revision': args['p_args']['revisionId']}
    with TestClient(create_app(Store(), object(), object(), lambda: 'owner')) as client:
        response = client.post(f'/cv-builder/drafts/{draft_id}/approve', json={'expectedVersion': 2})
    assert response.status_code == expected_status
    assert len(approvals) == (1 if expected_status == 200 else 0)


def test_pdf_metadata_uses_owner_scoped_fallback_when_fast_path_rpc_is_missing(caplog):
    from uuid import uuid4
    from fastapi.testclient import TestClient
    job_id,draft_id=str(uuid4()),str(uuid4())
    source={'repos':[]}
    job={'id':job_id,'draft_id':draft_id,'kind':'export','state':'COMPLETED',
         'input_version':2,'object_key':f'cv-builder/owner/{draft_id}/{uuid4()}.pdf'}
    draft={'id':draft_id,'github_job_id':str(uuid4()),'version':2,'approved_revision':str(uuid4()),
           'deleted_at':None,'source':source}
    class Store:
        def rpc(self,name,**args):
            if name=='cv_builder_pdf_metadata':raise PersistenceError(404,'PGRST202')
            if name=='cv_builder_operation' and args['p_action']=='job':return job
            if name=='cv_builder_operation' and args['p_action']=='read':return draft
            if name=='cv_builder_check_source':return None
            raise AssertionError((name,args))
    class Storage:
        def download(self,key):assert key==job['object_key'];return b'%PDF-fixture'
    class Sources:
        def evidence(self,user,job):
            assert user=='owner' and job==draft['github_job_id']
            return source
    with TestClient(create_app(Store(),Sources(),Storage(),lambda:'owner')) as client:
        response=client.get(f'/cv-builder/jobs/{job_id}/pdf')
    assert response.status_code==200 and response.content==b'%PDF-fixture'
    assert 'metadata RPC unavailable' in caplog.text


def test_pdf_download_uses_completed_owner_snapshot_when_source_is_temporarily_unavailable():
    from uuid import uuid4
    job_id, draft_id = str(uuid4()), str(uuid4())
    source = {'repos': []}
    job = {'id': job_id, 'draft_id': draft_id, 'kind': 'export', 'state': 'COMPLETED',
           'input_version': 2, 'object_key': f'cv-builder/owner/{draft_id}/{uuid4()}.pdf'}
    draft = {'id': draft_id, 'github_job_id': str(uuid4()), 'version': 2,
             'approved_revision': str(uuid4()), 'deleted_at': None, 'source': source}

    class Store:
        def rpc(self, name, **args):
            if name == 'cv_builder_pdf_metadata':
                raise PersistenceError(404, 'PGRST202')
            if name == 'cv_builder_check_source':
                raise PersistenceError(500, 'P0002')
            if name == 'cv_builder_operation' and args['p_action'] == 'job':
                return job
            if name == 'cv_builder_operation' and args['p_action'] == 'read':
                return draft
            raise AssertionError((name, args))

    class Storage:
        def download(self, key):
            assert key == job['object_key']
            return b'%PDF-offline-source'

    with TestClient(create_app(Store(), object(), Storage(), lambda: 'owner')) as client:
        response = client.get(f'/cv-builder/jobs/{job_id}/pdf')
    assert response.status_code == 200
    assert response.content == b'%PDF-offline-source'


def test_export_uses_approved_revision_without_rechecking_legacy_source():
    from uuid import uuid4
    draft_id = str(uuid4())
    draft = {'id': draft_id, 'version': 4, 'approved_revision': str(uuid4())}

    class Store:
        def rpc(self, name, **args):
            assert name == 'cv_builder_operation'
            if args['p_action'] == 'read':
                return draft
            if args['p_action'] == 'export':
                return {'id': args['p_args']['requestId'], 'state': 'QUEUED', 'kind': 'export'}
            raise AssertionError((name, args))

    with TestClient(create_app(Store(), object(), object(), lambda: 'owner')) as client:
        response = client.post(f'/cv-builder/drafts/{draft_id}/export',
                               json={'requestId': str(uuid4()), 'expectedVersion': 4})
    assert response.status_code == 202
