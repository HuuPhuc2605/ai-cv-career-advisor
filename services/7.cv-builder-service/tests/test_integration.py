"""Actual PostgreSQL contracts and FastAPI, with only remote providers mocked."""
import copy
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlparse

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from cvision_runtime.backend import PersistenceError
from app.domain import digest
from app.main import create_app
from app.worker import work

ROOT = Path(__file__).resolve().parents[3]
A = '11111111-1111-4111-8111-111111111111'
B = '22222222-2222-4222-8222-222222222222'


@pytest.fixture(scope='module')
def store():
    dsn = os.getenv('BUILDER_TEST_DSN')
    if not dsn:
        pytest.skip('BUILDER_TEST_DSN for dedicated local PostgreSQL required')
    parsed = urlparse(dsn)
    assert parsed.hostname in ('127.0.0.1','localhost') and parsed.port == 55447
    name = 'builder_test_' + uuid4().hex[:10]
    with psycopg.connect(dsn, autocommit=True) as db:
        db.execute('CREATE DATABASE ' + name)
    target = dsn.rsplit('/',1)[0] + '/' + name
    with psycopg.connect(target, autocommit=True) as db:
        for role in ('anon','authenticated','service_role'):
            if not db.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone():
                db.execute('CREATE ROLE ' + role)
        db.execute('''CREATE TABLE parser_deletions(user_id text PRIMARY KEY);
          CREATE TABLE cvs(id text PRIMARY KEY,user_id text,deleted_at timestamptz,document_type text,original_filename text,uploaded_at timestamptz);
          CREATE TABLE parser_revisions(id text PRIMARY KEY,user_id text,cv_id text,created_at timestamptz DEFAULT now(),parent_id text,confirmed bool,data jsonb);
          CREATE TABLE parser_jobs(id text,user_id text,cv_id text,task_id text,attempt int,state text,created_at timestamptz,result jsonb);
          CREATE FUNCTION parser_lock_account(text) RETURNS void LANGUAGE sql AS $$ SELECT pg_advisory_xact_lock(hashtextextended($1,0)) $$;
          CREATE FUNCTION matcher_history(text,jsonb) RETURNS jsonb LANGUAGE sql AS $$ SELECT '{}'::jsonb $$;''')
        for path in ('services/4.document_parser-service/migrations/202610150007_history.sql',
            'services/6.advisor_chatbot-service/migrations/202610170001_advisor.sql',
            'services/6.advisor_chatbot-service/migrations/202610170002_github.sql',
            'services/6.advisor_chatbot-service/migrations/202610200004_builder_evidence.sql',
            'services/6.advisor_chatbot-service/migrations/202610210002_github_job_status.sql',
            'services/6.advisor_chatbot-service/migrations/202610210003_queue_age.sql',
            'services/7.cv-builder-service/migrations/202610200001_builder.sql',
            'services/7.cv-builder-service/migrations/202610280001_appearance_only_save.sql',
            'services/7.cv-builder-service/migrations/202610280002_approve_saved_snapshot.sql',
            'services/7.cv-builder-service/migrations/202610280003_claim_export_snapshot.sql',
            'services/7.cv-builder-service/migrations/202610280004_export_snapshot_lifecycle.sql',
            'services/7.cv-builder-service/migrations/202610210001_pdf_fast_path.sql',
            'services/7.cv-builder-service/migrations/202610210002_queue_age.sql',
            'services/7.cv-builder-service/migrations/202610210004_hard_delete_drafts.sql',
            'services/7.cv-builder-service/migrations/202610270001_export_approved_snapshot.sql',
            'services/6.advisor_chatbot-service/migrations/202610210004_github_bulk_delete.sql'):
            db.execute((ROOT/path).read_text(encoding='utf-8'))
        db.execute("INSERT INTO cvs VALUES('cv',%s,NULL,'cv','Synthetic.pdf',now())",(A,))
        db.execute("INSERT INTO parser_revisions(id,user_id,cv_id,confirmed,data) VALUES('rev',%s,'cv',true,%s)",
            (A,Jsonb({'documentType':'cv','sourceSegments':[{'sourceId':'s1','text':'TypeScript. Giải thưởng học thuật.'}]})))
    class Store:
        def rpc(self,name,**kwargs):
            if name=='cv_builder_queue_age':
                return 10
            assert name in ('cv_builder_operation','cv_builder_save_appearance','cv_builder_approve_snapshot','cv_builder_claim_export_snapshot','cv_builder_create_export_snapshot','cv_builder_finish_export_snapshot','advisor_github','advisor_context','advisor_builder_evidence','advisor_github_delete_jobs','cv_builder_check_source','cv_builder_pdf_metadata','cv_builder_job_status','advisor_github_job_status','advisor_github_queue_age','cv_builder_queue_age')
            if name in ('advisor_github_queue_age','cv_builder_queue_age'):
                return 10
            keys = {'cv_builder_operation':['p_user_id','p_action','p_args'],'cv_builder_save_appearance':['p_user_id','p_draft','p_expected_version','p_request_id','p_profile'],'cv_builder_approve_snapshot':['p_user_id','p_draft','p_expected_version','p_revision_id','p_content_hash'],'cv_builder_claim_export_snapshot':['p_user','p_job','p_token'],'cv_builder_create_export_snapshot':['p_user_id','p_draft','p_expected_version','p_request_id'],'cv_builder_finish_export_snapshot':['p_user','p_job','p_token','p_result'],'advisor_github':['p_user_id','p_action','p_args'],
                'advisor_context':['p_user_id','p_context'],'advisor_builder_evidence':['p_user_id','p_job_id'],
                'advisor_github_delete_jobs':['p_user_id','p_job_ids'],
                'cv_builder_check_source':['p_user','p_draft'],
                'cv_builder_pdf_metadata':['p_user','p_job','p_version','p_revision'],
                'cv_builder_job_status':['p_user','p_job'],'advisor_github_job_status':['p_user_id','p_job_id'],
                'advisor_github_queue_age':['p_user_id','p_job_id'],'cv_builder_queue_age':['p_user','p_job']}[name]
            values = [Jsonb(kwargs[k]) if isinstance(kwargs[k],dict) else kwargs[k] for k in keys]
            try:
                with psycopg.connect(target) as db:
                    return db.execute('SELECT '+name+'('+','.join(['%s']*len(keys))+')',values).fetchone()[0]
            except psycopg.Error as error:
                raise PersistenceError(409,error.sqlstate) from None
        def sql(self,sql,args=()):
            with psycopg.connect(target) as db:
                reply=db.execute(sql,args)
                return reply.fetchall() if reply.description else None
    return Store()


def github(store,cv=None,partial=False):
    def op(action,**args):return store.rpc('advisor_github',p_user_id=A,p_action=action,p_args=args)
    gen,jid,token,fid=map(str,(uuid4(),uuid4(),uuid4(),uuid4()))
    op('connect',generation=gen,githubId=1,login='synthetic',credential='fixture',expiresAt='2099-01-01')
    op('create',id=jid,cvRevisionId=cv,connectionGeneration=gen,generation=str(uuid4()),repos=[{'repositoryId':8,'state':'QUEUED','sha':'a'*40}])
    assert op('claim',id=jid,token=token)['cv_revision_id']==cv
    op('progress',id=jid,token=token,done=True,repos=[{'repositoryId':8,'sha':'a'*40,'state':'COMPLETED',
        'scope':{'limited':partial},'findings':[{'id':fid,'skill':'typescript','level':'contribution','path':'PRIVATE.py'}]}])
    return jid,fid


class Sources:
    def __init__(self,store):self.store=store;self.revoked=False
    def evidence(self,user,jid):
        if self.revoked:raise ValueError('Permission revoked')
        return self.store.rpc('advisor_builder_evidence',p_user_id=user,p_job_id=jid)


class Storage:
    def __init__(self):self.objects={};self.fail=False
    def ready(self):pass
    def upload(self,key,value):self.objects[key]=value
    def download(self,key):return self.objects[key]
    def delete(self,key):
        if self.fail:raise ValueError()
        self.objects.pop(key,None)


class Generator:
    def __init__(self):self.sent=[]
    def generate(self,payload):
        self.sent.append(copy.deepcopy(payload))
        return [{'id':'education','title':'Học vấn','content':payload['profile']['education'],'citations':['user:education']},
            {'id':'skills','title':'Kỹ năng','content':'TypeScript','citations':[payload['facts'][0]['id']]}]


PROFILE={'name':'Nguyễn An','contact':'an@example.invalid','targetRole':'Intern','education':'Đại học Công nghệ','projects':'Dự án nhóm','language':'vi'}


def setup(store,monkeypatch,cv=None,partial=False):
    monkeypatch.setenv('CV_BUILDER_MODEL','fixture-model')
    if Path('C:/Windows/Fonts/arial.ttf').exists():monkeypatch.setenv('CV_BUILDER_FONT','C:/Windows/Fonts/arial.ttf')
    jid,fid=github(store,cv,partial)
    sources,storage,generator=Sources(store),Storage(),Generator()
    app=create_app(store,sources,storage,lambda:A)
    return TestClient(app),sources,storage,generator,jid,fid


@pytest.mark.parametrize('cv',[None,'rev'])
def test_full_workflow_pdf_owner_idempotency_and_revision_fencing(store,monkeypatch,cv,caplog):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch,cv)
    compact=store.rpc('advisor_github_job_status',p_user_id=A,p_job_id=jid)
    assert compact['repos'][0]['state']=='COMPLETED' and 'findings' not in compact['repos'][0]
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        body={'id':did,'githubJobId':jid,**({'cvRevisionId':cv} if cv else {})}
        assert client.post('/cv-builder/drafts',json=body).status_code==201
        assert client.post('/cv-builder/drafts',json=body).status_code==201
        draft=client.get(path).json()
        assert draft['comparison'][0]['coverage']==('present' if cv else 'not_applicable')
        save={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[{'id':fid,'role':'partial'}],'sections':draft['sections']}
        assert client.put(path,json=save).status_code==200
        assert client.put(path,json=save).status_code==200
        assert client.put(path,json={**save,'profile':{**PROFILE,'name':'different'}}).status_code==409
        preview=client.post(path+'/preview',json={'expectedVersion':2}).json()
        assert 'PRIVATE.py' not in str(preview)
        request={'requestId':str(uuid4()),'expectedVersion':2,'hash':preview['hash']}
        assert client.post(path+'/generate',json={**request,'hash':'0'*64}).status_code==409
        assert client.post(path+'/generate',json=request,headers={'X-CV-Workflow-ID':jid}).status_code==202
        assert 'workflow_id='+jid in caplog.text
        assert work(store,sources,generator,storage)
        assert generator.sent==[preview['payload']]
        assert client.post(path+'/generate',json=request).status_code==202
        draft=client.get(path).json();assert draft['version']==3
        assert client.post(path+'/approve',json={'expectedVersion':2}).status_code==409
        assert client.post(path+'/approve',json={'expectedVersion':3}).status_code==200
        sources.revoked = True
        export={'requestId':str(uuid4()),'expectedVersion':3}
        assert client.post(path+'/export',json=export).status_code==202
        queued=client.get('/cv-builder/jobs/'+export['requestId']+'/status')
        assert queued.status_code==200 and queued.json()['state']=='QUEUED'
        assert work(store,sources,generator,storage)
        completed=client.get('/cv-builder/jobs/'+export['requestId']+'/status')
        assert completed.status_code==200 and completed.json()['state']=='COMPLETED'
        assert set(completed.json())=={'id','state','kind','input_version','error_code'}
        pdfpath='/cv-builder/jobs/'+export['requestId']+'/pdf'
        assert client.get(pdfpath).content.startswith(b'%PDF-')
        if cv:
            from io import BytesIO
            from pypdf import PdfReader
            assert 'Giải thưởng học thuật' in '\n'.join(p.extract_text() for p in PdfReader(BytesIO(client.get(pdfpath).content)).pages)
        sources.revoked=True
        assert client.get(pdfpath).status_code==409
        sources.revoked=False
        with TestClient(create_app(store,sources,storage,lambda:B)) as other:
            assert other.get(path).status_code==404
            assert other.get(pdfpath).status_code==404
        # Saving after approval invalidates it; old PDF is never offered as current.
        save.update(requestId=str(uuid4()),expectedVersion=3,sections=draft['sections'])
        assert client.put(path,json=save).status_code==200
        assert client.get(pdfpath).status_code==409
        latest=client.get(path).json()
        sources.revoked=True
        appearance={**save,'requestId':str(uuid4()),'expectedVersion':latest['version'],
            'profile':{**save['profile'],'accentColor':'#13745B'}}
        assert client.put(path,json=appearance).status_code==200


def test_purge_during_upload_fences_finish_and_retries_storage_cleanup(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        client.put(path,json={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[],
            'sections':[{'id':'education','title':'Học vấn','content':PROFILE['education'],'citations':['user:education']}]})
        assert client.post(path+'/approve',json={'expectedVersion':2}).status_code==200
        jobid=str(uuid4());client.post(path+'/export',json={'requestId':jobid,'expectedVersion':2})
        def upload(key,value):
            storage.objects[key]=value
            store.rpc('advisor_github',p_user_id=A,p_action='delete',p_args={'id':jid})
        storage.upload=upload
        assert work(store,sources,generator,storage)
        assert client.get(path).status_code==404
        assert storage.objects
        store.sql("UPDATE cv_builder_cleanup SET not_before=now()-interval '1 second'")
        storage.fail=True;assert work(store,sources,generator,storage);assert storage.objects
        store.sql("UPDATE cv_builder_cleanup SET not_before=now()-interval '1 second'")
        storage.fail=False;assert work(store,sources,generator,storage);assert not storage.objects
        assert store.sql('SELECT 1 FROM cv_builder_drafts WHERE id=%s',(did,))==[]


def test_delete_draft_removes_database_row_when_no_pdf_cleanup_is_pending(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        assert client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid}).status_code==201
        response=client.delete(path)
        assert response.status_code==202
        assert response.json()=={'deleted':True,'deletionPending':False}
        assert store.sql('SELECT 1 FROM cv_builder_drafts WHERE id=%s',(did,))==[]


def test_delete_github_jobs_is_owner_scoped_purges_dependents_and_invalidates_bootstrap(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    jid2,_=github(store)
    did=str(uuid4())
    class MemoryCache:
        value=None
        def get(self,user):return self.value
        def put(self,user,value):self.value=value
        def invalidate(self,user):self.value=None
        def close(self):pass
    with client:
        client.app.state.cache=MemoryCache()
        assert client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid2}).status_code==201
        assert len(client.get('/cv-builder/bootstrap').json()['jobs']['items'])==2
        response=client.request('DELETE','/cv-builder/github-jobs',json={'ids':[jid,jid2]})
        assert response.status_code==200 and response.json()=={'deleted':2,'all':False}
        refreshed=client.get('/cv-builder/bootstrap').json()
        assert refreshed['jobs']['items']==[] and refreshed['drafts']['items']==[]
        assert client.get('/cv-builder/drafts/'+did).status_code==404
        assert store.sql('SELECT 1 FROM advisor_github_jobs WHERE id=ANY(%s::uuid[])',([jid,jid2],))==[]


def test_delete_all_github_jobs_does_not_require_a_displayed_job_id(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        assert client.request('DELETE','/cv-builder/github-jobs').json()=={'deleted':1,'all':True}
        assert store.sql('SELECT 1 FROM advisor_github_jobs WHERE user_id=%s',(A,))==[]


def test_concurrent_save_and_late_llm_finish_cannot_overwrite_new_input(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        base={'draftId':did,'expectedVersion':1,'profile':PROFILE,'selections':[{'id':fid,'role':'mine'}],'sections':[]}
        def save(_):
            try:return store.rpc('cv_builder_operation',p_user_id=A,p_action='save',p_args={**base,'requestId':str(uuid4())})['version']
            except PersistenceError:return 'conflict'
        with ThreadPoolExecutor(2) as pool:assert sorted(map(str,pool.map(save,range(2))))==['2','conflict']
        preview=client.post(path+'/preview',json={'expectedVersion':2}).json()
        client.post(path+'/generate',json={'requestId':str(uuid4()),'expectedVersion':2,'hash':preview['hash']})
        def late(payload):
            store.rpc('cv_builder_operation',p_user_id=A,p_action='save',p_args={**base,'expectedVersion':2,'requestId':str(uuid4()),'profile':{**PROFILE,'name':'New name'}})
            return [{'id':'x','title':'Học vấn','content':PROFILE['education'],'citations':['user:education']}]
        generator.generate=late
        assert work(store,sources,generator,storage)
        draft=client.get(path).json()
        assert draft['version']==3 and draft['profile']['name']=='New name' and not draft['sections']
        assert draft['jobs'][0]['state']=='FAILED'


def test_partial_requires_explicit_acceptance_and_snapshot_retry_invalidates(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch,partial=True)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        client.put(path,json={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[{'id':fid,'role':'mine'}],'sections':[]})
        preview=client.post(path+'/preview',json={'expectedVersion':2}).json()
        body={'requestId':str(uuid4()),'expectedVersion':2,'hash':preview['hash']}
        assert client.post(path+'/generate',json=body).status_code==409
        assert client.post(path+'/generate',json={**body,'acceptPartial':True}).status_code==202
        store.sql('UPDATE advisor_github_jobs SET generation=%s WHERE id=%s',(uuid4(),jid))
        assert work(store,sources,generator,storage)
        assert not generator.sent
        assert client.post(path+'/approve',json={'expectedVersion':2}).status_code==409


def test_legacy_cv_job_still_supports_preview_and_repo_only_cannot_generate_chat(store,monkeypatch):
    jid,fid=github(store,cv='rev')
    args={'id':jid,'generation':store.rpc('advisor_github',p_user_id=A,p_action='read',p_args={'id':jid})['generation'],
        'payload':{'version':1,'facts':[],'cv':[]},'hash':'a'*64}
    assert store.rpc('advisor_github',p_user_id=A,p_action='preview',p_args=args)['ok']
    rid,_=github(store)
    with pytest.raises(PersistenceError):
        store.rpc('advisor_github',p_user_id=A,p_action='preview',p_args={**args,'id':rid})


def test_expired_export_cleanup_cannot_delete_replacement_pdf(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        client.put(path,json={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[],
            'sections':[{'id':'education','title':'Education','content':PROFILE['education'],'citations':['user:education']}]})
        client.post(path+'/approve',json={'expectedVersion':2})
        jobid=str(uuid4());client.post(path+'/export',json={'requestId':jobid,'expectedVersion':2})
        op=lambda action,**args:store.rpc('cv_builder_operation',p_user_id=A,p_action=action,p_args=args)
        a,b=str(uuid4()),str(uuid4())
        old=op('claim',id=jobid,token=a)
        store.sql("UPDATE cv_builder_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(jobid,))
        replacement=op('claim',id=jobid,token=b)
        assert old['object_key']!=replacement['object_key']
        storage.upload(replacement['object_key'],b'%PDF-winner')
        op('finish',id=jobid,token=b,result={'bytes':11})
        storage.upload(old['object_key'],b'%PDF-late')
        with pytest.raises(PersistenceError):op('finish',id=jobid,token=a,result={})
        store.rpc('cv_builder_operation',p_user_id='',p_action='cleanup_register',p_args={'objectKey':old['object_key'],'draftId':did})
        assert work(store,sources,generator,storage)
        assert replacement['object_key'] in storage.objects and old['object_key'] not in storage.objects
        assert client.get('/cv-builder/jobs/'+jobid+'/pdf').content==b'%PDF-winner'


def test_finish_commit_with_lost_response_does_not_cleanup_successful_pdf(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        client.put(path,json={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[],
            'sections':[{'id':'education','title':'Education','content':PROFILE['education'],'citations':['user:education']}]})
        client.post(path+'/approve',json={'expectedVersion':2})
        jobid=str(uuid4());client.post(path+'/export',json={'requestId':jobid,'expectedVersion':2})
        class LostResponse:
            def rpc(self,name,**args):
                result=store.rpc(name,**args)
                if name=='cv_builder_operation' and args['p_action']=='finish':raise PersistenceError(503)
                return result
        assert work(LostResponse(),sources,generator,storage)
        job=client.get('/cv-builder/jobs/'+jobid).json()
        assert job['state']=='COMPLETED'
        assert not store.sql('SELECT 1 FROM cv_builder_cleanup WHERE object_key=%s',(job['object_key'],))
        assert client.get('/cv-builder/jobs/'+jobid+'/pdf').content.startswith(b'%PDF-')


def test_selected_skills_survive_model_omission_and_appear_in_pdf(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch)
    generator.generate=lambda payload:[{'id':'education','title':'Education','content':PROFILE['education'],'citations':['user:education']}]
    with client:
        did=str(uuid4());path='/cv-builder/drafts/'+did
        client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid})
        body={'requestId':str(uuid4()),'expectedVersion':1,'profile':PROFILE,'selections':[{'id':fid,'role':'partial'}],'sections':[]}
        assert client.put(path,json=body).status_code==200
        preview=client.post(path+'/preview',json={'expectedVersion':2}).json()
        assert preview['payload']['facts'][0]['id']=='github:'+fid
        client.post(path+'/generate',json={'requestId':str(uuid4()),'expectedVersion':2,'hash':preview['hash']})
        work(store,sources,generator,storage)
        draft=client.get(path).json()
        assert any(s['content']=='typescript' and s['citations']==['github:'+fid] for s in draft['sections'])
        assert client.post(path+'/approve',json={'expectedVersion':3}).status_code==200
        eid=str(uuid4());client.post(path+'/export',json={'requestId':eid,'expectedVersion':3})
        work(store,sources,generator,storage)
        from io import BytesIO
        from pypdf import PdfReader
        raw=client.get('/cv-builder/jobs/'+eid+'/pdf').content
        assert 'typescript' in '\n'.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)


def test_cv_delete_and_account_tombstone_purge_builder_and_block_recreation(store,monkeypatch):
    client,sources,storage,generator,jid,fid=setup(store,monkeypatch,cv='rev')
    with client:
        did=str(uuid4());client.post('/cv-builder/drafts',json={'id':did,'githubJobId':jid,'cvRevisionId':'rev'})
        store.sql("UPDATE cvs SET deleted_at=now() WHERE id='cv'")
        assert client.get('/cv-builder/drafts/'+did).status_code==404
        status=client.get('/cv-builder/deletions/'+did);assert status.status_code==200 and status.json()['deleted']
        store.sql("UPDATE cvs SET deleted_at=NULL WHERE id='cv'")
        rid=str(uuid4());assert client.post('/cv-builder/drafts',json={'id':rid,'githubJobId':jid}).status_code==201
        store.sql('INSERT INTO parser_deletions VALUES(%s)',(A,))
        assert client.get('/cv-builder/drafts/'+rid).status_code==404
        assert client.post('/cv-builder/drafts',json={'id':str(uuid4()),'githubJobId':jid}).status_code==409


def test_cleanup_registry_reconciles_upload_after_initial_cleanup(store,monkeypatch):
    key='cv-builder/'+A+'/'+str(uuid4())+'/'+str(uuid4())+'.pdf'
    did=key.split('/')[2]
    op=lambda action,**args:store.rpc('cv_builder_operation',p_user_id='',p_action=action,p_args=args)
    op('cleanup_register',objectKey=key,draftId=did)
    storage=Storage()
    assert work(store,None,None,storage)
    # A suspended uploader writes after the first cleanup and crashes before catch.
    storage.objects[key]=b'%PDF-late'
    store.sql("UPDATE cv_builder_cleanup SET not_before=now()-interval '1 second' WHERE object_key=%s",(key,))
    assert work(store,None,None,storage)
    assert not storage.objects
