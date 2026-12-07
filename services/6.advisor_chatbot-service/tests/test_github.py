import hashlib
import json
import os
import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from app.github_client import GithubClient, GithubError, GithubConfig
from app.github_evidence import canonical, digest, extract, preview, validate_suggestions
from app.github_worker import collect, readme_overview
from app.main import create_app


def test_enum_extraction_and_no_source_outbound():
    code = 'import redis\nredis.get("SUPER_PRIVATE_CODE")\n'
    findings = extract('private/org/cache.py', code, True)
    assert any(f['skill']=='redis' and f['level']=='contribution' for f in findings)
    assert extract('node_modules/x.py', code, True)==[]
    assert all(f['level']!='contribution' for f in extract('cache.py',code,True,True))
    job={'repos':[{'findings':[{**findings[0],'id':str(uuid4())}]}],
         'cv':{'data':{'sourceSegments':[{'text':'Built a cache service'},{'text':'secret=oops'},{'text':'https://internal.invalid'}]}}}
    value=preview(job,[{'id':job['repos'][0]['findings'][0]['id'],'role':'partial'}],['0'])
    encoded=canonical(value)
    assert not any(s in encoded for s in ('SUPER_PRIVATE_CODE','private/org','secret=','internal.invalid'))
    assert digest(value)==hashlib.sha256(encoded.encode()).hexdigest()
    assert digest(value)!=digest({**value,'cv':[]})
    with pytest.raises(KeyError):preview(job,[{'id':'fake','role':'mine'}],[])
    with pytest.raises(KeyError):preview(job,[{'id':value['facts'][0]['id'],'role':'mine'}],['1'])


@pytest.mark.parametrize('role,level,allowed', [('mine','implementation',True),('partial','contribution',True),('unsure','contribution',False),('notmine','implementation',False),('mine','technology',False)])
def test_rewrite_requires_role_and_implementation(role,level,allowed):
    payload={'facts':[{'id':'opaque','skill':'redis','level':level,'role':role}],'cv':[]}
    reply={'blocks':[{'kind':'rewrite','text':'Contributed to Redis caching.','citations':['github:opaque']}]}
    if allowed:assert validate_suggestions(reply,payload)['blocks']
    else:
        with pytest.raises(ValueError):validate_suggestions(reply,payload)
    reply['blocks'][0]['text']='Improved performance 99%'
    with pytest.raises(ValueError):validate_suggestions(reply,payload)


def test_permissions_require_user_app_intersection_and_immutable_identity():
    paths=[]
    def handler(req):
        paths.append(req.url.path)
        if req.url.path=='/user':return httpx.Response(200,json={'id':7,'login':'changed-name'})
        if req.url.path=='/user/installations':return httpx.Response(200,json={'total_count':2,'installations':[{'app_id':42,'id':12},{'app_id':99,'id':99}]})
        if req.url.path=='/user/installations/12/repositories':return httpx.Response(200,json={'repositories':[{'id':8,'full_name':'org/private','private':True,'fork':False}]})
        if req.url.path=='/repositories/8':return httpx.Response(200,json={'id':8,'full_name':'org/private','private':True,'fork':False})
        if req.url.path=='/repositories/99':return httpx.Response(200,json={'id':99,'full_name':'org/uninstalled','private':False,'fork':False})
        raise AssertionError(req.url)
    client=GithubClient('not-real','42',transport=httpx.MockTransport(handler))
    assert client.verify(7,[{'repositoryId':8}])[8]['private']
    with pytest.raises(GithubError,match='RELINK_REQUIRED'):client.verify(9,[])
    assert client.verify(7,[{'repositoryId':99}])[99]['name']=='org/uninstalled'
    assert '/user/installations/99/repositories' not in paths
    client.http.close()


def test_repository_pages_return_five_then_continue_without_rescanning_repositories():
    calls=[]
    installations=[{'app_id':42,'id':12}]
    repos=[{'id':i,'full_name':f'owner/repo-{i}','private':False,'fork':False} for i in range(1,12)]
    client=GithubClient('not-real','42',transport=httpx.MockTransport(lambda _:httpx.Response(200,json={})))
    def get(path,params=None):
        calls.append((path,params))
        if path=='/user/installations':return {'total_count':1,'installations':installations}
        page=params['page'];size=params['per_page'];start=(page-1)*size
        return {'total_count':len(repos),'repositories':repos[start:start+size]}
    client.get=get
    first=client.repositories_page()
    second=client.repositories_page(first['nextCursor'])
    third=client.repositories_page(second['nextCursor'])
    assert [len(first['items']),len(second['items']),len(third['items'])]==[5,5,1]
    assert [item['repositoryId'] for item in first['items']+second['items']+third['items']]==list(range(1,12))
    assert first['nextCursor'] and second['nextCursor'] and third['nextCursor'] is None
    pages=[params for path,params in calls if path.endswith('/repositories')]
    assert [params['page'] for params in pages]==[1,2,3]
    assert all(params['per_page']==5 for params in pages)
    with pytest.raises(GithubError,match='INVALID_CURSOR'):
        client.repositories_page('not-a-valid-cursor')
    client.http.close()


def test_repository_page_cursor_preserves_items_across_multiple_installations():
    calls=[]
    client=GithubClient('not-real','42',transport=httpx.MockTransport(lambda _:httpx.Response(200,json={})))
    def get(path,params=None):
        calls.append(path)
        if path=='/user/installations':return {'total_count':2,'installations':[{'app_id':42,'id':12},{'app_id':42,'id':13}]}
        count=3 if path.endswith('/12/repositories') else 5
        values=[{'id':(12 if count==3 else 13)*100+i,'full_name':f'owner/repo-{i}','private':False,'fork':False} for i in range(count)]
        return {'total_count':count,'repositories':values}
    client.get=get
    first=client.repositories_page()
    second=client.repositories_page(first['nextCursor'])
    assert len(first['items'])==5 and len(second['items'])==3
    assert [r['repositoryId'] for r in first['items']+second['items']]==[1200,1201,1202,1300,1301,1302,1303,1304]
    assert second['nextCursor'] is None
    client.http.close()


def test_compact_github_job_status_does_not_return_findings():
    class StatusStore:
        def rpc(self,name,**kwargs):
            assert name=='advisor_github_job_status'
            assert kwargs['p_user_id']=='owner'
            return {'id':kwargs['p_job_id'],'state':'RUNNING','usable':True,
                    'repos':[{'repositoryId':8,'name':'demo/repo','state':'COMPLETED','scope':{'files':5}}]}
    from test_advisor import FakeLLM
    job_id=str(uuid4())
    with TestClient(create_app(StatusStore(),FakeLLM(),lambda:'owner')) as client:
        response=client.get(f'/github/jobs/{job_id}/status')
    assert response.status_code==200
    assert response.json()['repos'][0]['scope']['files']==5
    assert 'findings' not in response.json()['repos'][0]


def test_github_job_status_falls_back_when_compact_rpc_migration_is_missing(caplog):
    from cvision_runtime.backend import PersistenceError
    from test_advisor import FakeLLM
    job_id=str(uuid4())
    class LegacyStatusStore:
        def rpc(self,name,**kwargs):
            if name=='advisor_github_job_status':raise PersistenceError(404,'PGRST202')
            assert name=='advisor_github'
            assert kwargs['p_action']=='read' and kwargs['p_args']=={'id':job_id}
            return {'id':job_id,'state':'RUNNING','usable':True,'cv':{'data':{'private':'excluded'}},
                    'repos':[{'repositoryId':8,'name':'demo/repo','state':'COMPLETED','scope':{'files':5},
                              'findings':[{'skill':'private'}]}]}
    with TestClient(create_app(LegacyStatusStore(),FakeLLM(),lambda:'owner')) as client:
        response=client.get(f'/github/jobs/{job_id}/status')
    assert response.status_code==200
    assert response.json()=={'id':job_id,'state':'RUNNING','usable':True,
                             'repos':[{'repositoryId':8,'name':'demo/repo','state':'COMPLETED','scope':{'files':5}}]}
    assert 'PGRST202' in caplog.text


def test_api_budget_quota_redirect_and_deadline():
    client=GithubClient('not-real','42',transport=httpx.MockTransport(lambda _:httpx.Response(200,json={})),budget=1)
    assert client.get('/user')=={}
    with pytest.raises(GithubError,match='READ_LIMIT'):client.get('/user')
    client.http.close()
    for status,code in [(302,'GITHUB_UNAVAILABLE'),(401,'RELINK_REQUIRED'),(429,'QUOTA'),(404,'PERMISSION_REQUIRED')]:
        c=GithubClient('not-real','42',transport=httpx.MockTransport(lambda _,s=status:httpx.Response(s)))
        with pytest.raises(GithubError,match=code):c.get('/user')
        c.http.close()


def test_empty_repository_409_is_not_treated_as_github_outage():
    count=0
    def handler(_):
        nonlocal count
        count+=1
        return httpx.Response(409,json={'message':'Git Repository is empty.'})
    client=GithubClient('not-real','42',transport=httpx.MockTransport(handler))
    with pytest.raises(GithubError,match='EMPTY_REPOSITORY'):
        client.get('/repositories/8/commits',{'per_page':1})
    assert count==1
    client.http.close()


def test_no_app_feature_disabled_does_not_break_chat(monkeypatch):
    from test_advisor import FakeStore, FakeLLM
    monkeypatch.setenv('GITHUB_CLIENT_ID','')
    with TestClient(create_app(FakeStore(),FakeLLM(),lambda:'owner')) as client:
        assert client.get('/github/status').json()=={'configured':False,'connected':False}
        assert client.post('/github/link').status_code==503
        assert client.get('/health').status_code==200


@pytest.mark.parametrize('code,expected', [('', 'Kết nối cơ sở dữ liệu'), ('PGRST202','SQL002'), ('23502','23502')])
def test_persistence_diagnostics_distinguish_network_schema_and_database(monkeypatch,code,expected,caplog):
    from test_advisor import FakeLLM
    from cvision_runtime.backend import PersistenceError
    from cryptography.fernet import Fernet
    for key,value in {'GITHUB_APP_ID':'42','GITHUB_CLIENT_ID':'synthetic','GITHUB_CLIENT_SECRET':'synthetic',
                      'GITHUB_APP_SLUG':'demo','GITHUB_REDIRECT_URI':'http://127.0.0.1:8080/',
                      'GITHUB_TOKEN_KEY':Fernet.generate_key().decode()}.items():monkeypatch.setenv(key,value)
    class BrokenStore:
        def rpc(self,*_,**__):raise PersistenceError(503,code)
    with TestClient(create_app(BrokenStore(),FakeLLM(),lambda:'private-owner')) as client:
        response=client.get('/github/status')
    assert response.status_code==503 and expected in response.json()['detail']
    assert 'private-owner' not in caplog.text and 'synthetic' not in caplog.text


def test_create_github_job_logs_stages_and_enqueues(monkeypatch,caplog):
    import logging
    from cryptography.fernet import Fernet
    from cvision_runtime.backend import PersistenceError
    from test_advisor import FakeLLM
    caplog.set_level(logging.INFO,logger='advisor.github')
    for key,value in {'GITHUB_APP_ID':'42','GITHUB_CLIENT_ID':'synthetic','GITHUB_CLIENT_SECRET':'synthetic',
                      'GITHUB_APP_SLUG':'demo','GITHUB_REDIRECT_URI':'http://127.0.0.1:8080/',
                      'GITHUB_TOKEN_KEY':Fernet.generate_key().decode()}.items():monkeypatch.setenv(key,value)

    class Store:
        def rpc(self,name,**kwargs):
            action=kwargs['p_action'];args=kwargs['p_args']
            if action=='read':raise PersistenceError(404,'P0002')
            if action=='credentials':return {'github_id':7,'generation':'generation','credential':'encrypted','expires_at':'2099-01-01T00:00:00+00:00'}
            if action=='create':return {'id':args['id']}
            raise AssertionError(action)

    class Client:
        http=httpx.Client()
        def verify(self,github_id,selected,installation_scope=False):
            assert github_id==7 and installation_scope
            return {8:{'repositoryId':8,'name':'owner/repo','private':False,'fork':False}}
        def get(self,path,params=None):return [{'sha':'a'*40}]

    import app.github_api as github_api
    monkeypatch.setattr(github_api,'token_client',lambda *_:Client())
    job_id=str(uuid4())
    with TestClient(create_app(Store(),FakeLLM(),lambda:'owner')) as client:
        response=client.post('/github/jobs',json={'id':job_id,'repositoryIds':[8]})
    assert response.status_code==201 and response.json()=={'id':job_id}
    assert f'workflow_id={job_id}' in caplog.text
    assert 'stage=github_permission_precheck' in caplog.text
    assert 'stage=github_pin_commits' in caplog.text
    assert 'stage=github_job_enqueue' in caplog.text


def test_pinned_collect_excludes_symlink_and_unrelated_authors():
    import base64
    sha='a'*40
    class Client:
        def get(self,path,params=None):
            if path=='/repositories/8':return {'full_name':'org/private','fork':False}
            if path.endswith('/commits'):return [{'sha':sha,'author':{'id':999}}]
            if path.endswith('/pulls'):return []
            if '/git/trees/' in path:return {'tree':[{'path':'a.py','type':'blob','mode':'100644','sha':'b'*40,'size':20},{'path':'secret.py','type':'blob','mode':'120000','sha':'c'*40,'size':20}]}
            if path.endswith('b'*40):return {'encoding':'base64','size':20,'content':base64.b64encode(b'import redis').decode()}
            raise AssertionError(path)
    value=collect(Client(),{'repositoryId':8,'sha':sha},7,{'data':{'sourceSegments':[{'text':'Redis project'}]}})
    assert value['sha']==sha and value['scope']['files']==1
    assert all(f['level']!='contribution' for f in value['findings'])
    assert next(f for f in value['findings'] if f['skill']=='redis')['coverage']=='present'


def test_readme_overview_uses_repository_description_and_feature_section():
    overview=readme_overview('''# Campus Planner\n\nA web application for students to organize courses and assignments.\n\n## Features\n- Build a weekly timetable.\n- Track assignment deadlines.\n\n## Installation\nRun npm install.\n''')
    assert 'A web application for students to organize courses and assignments.' in overview
    assert 'Build a weekly timetable.' in overview
    assert 'Track assignment deadlines.' in overview
    assert 'Run npm install' not in overview


def test_collect_persists_readme_summary_at_pinned_sha():
    import base64
    from urllib.parse import quote
    sha='a'*40;readme_sha='c'*40
    content=b'# Course Hub\n\nA platform for managing university courses.\n\n## Features\n- Browse courses.\n- Enroll in a course.\n'
    class Client:
        def get(self,path,params=None):
            if path=='/repositories/8':return {'full_name':'org/course-hub','fork':False}
            if path.endswith('/commits'):return []
            if path.endswith('/pulls'):return []
            if '/git/trees/' in path:return {'tree':[{'path':'README.md','type':'blob','mode':'100644','sha':readme_sha,'size':len(content)}]}
            if path.endswith(readme_sha):return {'encoding':'base64','size':len(content),'content':base64.b64encode(content).decode()}
            raise AssertionError(path)
    value=collect(Client(),{'repositoryId':8,'sha':sha},7,None)
    project=value['project']
    assert project['sha']==sha and project['path']=='README.md'
    assert 'managing university courses' in project['description']
    assert 'Browse courses.' in project['description'] and 'Enroll in a course.' in project['description']
    assert project['url']==f'https://github.com/org/course-hub/blob/{sha}/{quote("README.md",safe="/")}'


def test_worker_retry_earlier_repo_finishes_when_last_repo_already_complete(monkeypatch):
    from app.github_worker import work
    from types import SimpleNamespace
    calls=[]
    job={'repos':[{'repositoryId':8,'state':'FAILED'},{'repositoryId':9,'state':'COMPLETED'}],'cv':{}}
    class Store:
        def rpc(self,_,**kw):
            if _=='advisor_github_queue_age':return 5
            action,args=kw['p_action'],kw['p_args'];calls.append((action,args))
            if action=='next':return {'id':'job','user':'a'}
            if action=='claim':return job
            if action=='credentials':return {'github_id':7}
            if action=='read':return {'state':'RUNNING'}
            return {}
    client=SimpleNamespace(http=SimpleNamespace(close=lambda:None),verify=lambda *_:None)
    monkeypatch.setattr('app.github_worker.token_client',lambda *_:client)
    monkeypatch.setattr('app.github_worker.collect',lambda *args:{**args[1],'state':'COMPLETED'})
    assert work(Store(),None)
    assert [a for action,a in calls if action=='progress'][-1]['done']


def test_worker_permission_loss_discards_new_findings(monkeypatch):
    from app.github_worker import work
    from types import SimpleNamespace
    writes=[]
    job={'repos':[{'repositoryId':8,'state':'QUEUED'}],'cv':{}}
    class Store:
        def rpc(self,_,**kw):
            if _=='advisor_github_queue_age':return 5
            action,args=kw['p_action'],kw['p_args']
            if action=='next':return {'id':'job','user':'a'}
            if action=='claim':return job
            if action=='credentials':return {'github_id':7}
            if action=='progress':writes.append(args)
            return {}
    class Client:
        http=SimpleNamespace(close=lambda:None)
        n=0
        def verify(self,*_):
            self.n+=1
            if self.n>1:raise GithubError('PERMISSION_REQUIRED')
    monkeypatch.setattr('app.github_worker.token_client',lambda *_:Client())
    monkeypatch.setattr('app.github_worker.collect',lambda *args:{**args[1],'state':'COMPLETED','findings':[{'skill':'PRIVATE_NEW'}]})
    assert work(Store(),None)
    assert writes[-1]['repos'][0]['findings']==[] and writes[-1]['repos'][0]['state']=='FAILED'


@pytest.mark.skipif(not os.getenv('ADVISOR_TEST_DSN'),reason='isolated PostgreSQL required')
def test_github_sql_owner_consent_revoke_delete_and_account_fences(monkeypatch):
    import psycopg
    from psycopg.types.json import Jsonb
    from urllib.parse import urlparse
    target=urlparse(os.environ['ADVISOR_TEST_DSN'])
    assert target.hostname in ('localhost','127.0.0.1') and target.path=='/advisor_test'
    root=Path(__file__).resolve().parents[1]
    with psycopg.connect(os.environ['ADVISOR_TEST_DSN'],autocommit=True) as db:
        db.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public')
        for role in ('anon','authenticated','service_role'):
            if not db.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone():db.execute(f'CREATE ROLE {role}')
        db.execute('''CREATE TABLE parser_deletions(user_id text PRIMARY KEY);
          CREATE TABLE cvs(id text,user_id text,deleted_at timestamptz,document_type text,original_filename text);
          CREATE TABLE parser_revisions(id text,user_id text,cv_id text,created_at timestamptz,parent_id text,confirmed bool);
          CREATE FUNCTION parser_lock_account(text) RETURNS void LANGUAGE sql AS $$ SELECT pg_advisory_xact_lock(hashtextextended($1,0)) $$;
          CREATE FUNCTION parser_history(text,jsonb) RETURNS jsonb LANGUAGE plpgsql AS $$ BEGIN
           IF $1<>'a' THEN RAISE EXCEPTION 'Owner' USING ERRCODE='P0002'; END IF;
           RETURN '{"revisionId":"rev","confirmed":true,"data":{"documentType":"cv","sourceSegments":[{"sourceId":"s","text":"Redis"}]}}'; END $$;
          CREATE FUNCTION matcher_history(text,jsonb) RETURNS jsonb LANGUAGE sql AS $$ SELECT '{}'::jsonb $$;''')
        for name in ('202610170001_advisor.sql','202610170002_github.sql','202610210003_queue_age.sql'):db.execute((root/'migrations'/name).read_text(encoding='utf-8'))
        def op(action,user='a',**args):return db.execute('SELECT advisor_github(%s,%s,%s)',(user,action,Jsonb(args))).fetchone()[0]
        def chat(action,**args):return db.execute('SELECT advisor_operation(%s,%s,%s)',('a',action,Jsonb(args))).fetchone()[0]
        gen,jid,token=map(str,(uuid4(),uuid4(),uuid4()))
        op('oauth_start',hash='h',verifier='ciphertext')
        with pytest.raises(psycopg.errors.NoDataFound):op('oauth_consume',user='b',hash='h')
        assert op('oauth_consume',hash='h')['verifier']=='ciphertext'
        with pytest.raises(psycopg.errors.NoDataFound):op('oauth_consume',hash='h')
        op('connect',generation=gen,githubId=7,login='x',credential='cipher',expiresAt='2099-01-01T00:00:00Z')
        op('create',id=jid,connectionGeneration=gen,cvRevisionId='rev',repos=[{'repositoryId':8,'state':'QUEUED'}],generation=str(uuid4()))
        with pytest.raises(psycopg.errors.NoDataFound):op('read',user='b',id=jid)
        assert op('claim',id=jid,token=token)['state']=='RUNNING'
        with pytest.raises(psycopg.errors.RaiseException):op('claim',id=jid,token=str(uuid4()))
        finding_id=str(uuid4())
        op('progress',id=jid,token=token,repos=[{'repositoryId':8,'state':'COMPLETED','name':'PRIVATE_REPO',
          'findings':[{'id':finding_id,'skill':'redis','level':'implementation','path':'PRIVATE_PATH.py'}]}],done=True)
        generation=op('read',id=jid)['generation']
        # Exercise actual API -> stored consent -> actual Gemini HTTP request body.
        from cryptography.fernet import Fernet
        from app.pipeline import GeminiClient
        from types import SimpleNamespace
        for key,value in {'GITHUB_APP_ID':'42','GITHUB_CLIENT_ID':'synthetic','GITHUB_CLIENT_SECRET':'synthetic',
                          'GITHUB_APP_SLUG':'demo','GITHUB_REDIRECT_URI':'http://127.0.0.1:8080/',
                          'GITHUB_TOKEN_KEY':Fernet.generate_key().decode()}.items():monkeypatch.setenv(key,value)
        class Verify:
            http=SimpleNamespace(close=lambda:None)
            def verify(self,*_,**__):return {}
        monkeypatch.setattr('app.github_api.token_client',lambda *_:Verify())
        class SqlStore:
            def rpc(self,name,**kwargs):
                assert name in ('advisor_github','advisor_operation')
                from cvision_runtime.backend import PersistenceError
                try:
                    with psycopg.connect(os.environ['ADVISOR_TEST_DSN'],autocommit=True) as connection:
                        return connection.execute(f'SELECT {name}(%s,%s,%s)',(kwargs['p_user_id'],kwargs['p_action'],Jsonb(kwargs['p_args']))).fetchone()[0]
                except psycopg.Error as error:
                    raise PersistenceError(409,error.sqlstate) from None
        outbound=[]
        def provider(request):
            outbound.append(json.loads(json.loads(request.content)['contents'][0]['parts'][0]['text']))
            return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'blocks':[{'kind':'question','text':'Which part did you implement?','citations':[]}]})}]}}]})
        llm=GeminiClient('synthetic','test-model',transport=httpx.MockTransport(provider))
        with TestClient(create_app(SqlStore(),llm,lambda:'a')) as api:
            reviewed=api.post(f'/github/jobs/{jid}/preview',json={'selections':[{'id':finding_id,'role':'unsure'}],'segmentIds':['0']})
            assert reviewed.status_code==200
            saved=reviewed.json()
            assert api.post(f'/github/jobs/{jid}/generate',json={'hash':'0'*64}).status_code==409
            assert not outbound
            assert api.post(f'/github/jobs/{jid}/generate',json={'hash':saved['hash']}).status_code==200
            assert outbound==[saved['payload']]
            assert not any(s in canonical(outbound) for s in ('PRIVATE_REPO','PRIVATE_PATH','cipher'))
        payload={'facts':[{'id':str(uuid4()),'skill':'redis','level':'implementation','role':'mine'}],'cv':[],'version':1}
        op('preview',id=jid,generation=generation,payload=payload,hash=digest(payload))
        with pytest.raises(psycopg.errors.InvalidParameterValue):op('begin_send',id=jid,hash='wrong',token=token)
        assert op('begin_send',id=jid,hash=digest(payload),token=token)['payload']==payload
        with pytest.raises(psycopg.errors.RaiseException):op('finish',id=jid,hash=digest(payload),token=str(uuid4()),result={})
        op('finish',id=jid,hash=digest(payload),token=token,result={'blocks':[]})
        sid=str(uuid4())
        chat('create',id=sid,title='Derived',context={'kind':'github','githubJobId':jid})
        assert chat('context',sessionId=sid)['github']==payload
        assert op('read',id=jid)['chatCount']==1
        # Deleting job deletes whole derived chat and fences late completion.
        op('delete',id=jid)
        assert db.execute('SELECT count(*) FROM advisor_sessions').fetchone()[0]==0
        with pytest.raises(psycopg.errors.NoDataFound):op('finish',id=jid,hash=digest(payload),token=token,result={})
        # A queued worker cannot commit after local disconnect, even with old token.
        jid=str(uuid4());op('create',id=jid,connectionGeneration=gen,cvRevisionId='rev',repos=[{'repositoryId':8,'state':'QUEUED'}],generation=str(uuid4()))
        op('claim',id=jid,token=token)
        # Worker crash: previous lease expires, new token wins; old token stays fenced.
        db.execute("UPDATE advisor_github_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(jid,))
        new_token=str(uuid4())
        op('claim',id=jid,token=new_token)
        with pytest.raises(psycopg.errors.RaiseException):op('progress',id=jid,token=token,repos=[],done=True)
        op('progress',id=jid,token=new_token,repos=[{'repositoryId':8,'state':'COMPLETED'}],done=True)
        generation=op('read',id=jid)['generation']
        op('preview',id=jid,generation=generation,payload=payload,hash=digest(payload))
        op('begin_send',id=jid,token=new_token,hash=digest(payload))
        db.execute("UPDATE advisor_github_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(jid,))
        assert op('read',id=jid)['state']=='REVIEW'
        with pytest.raises(psycopg.errors.RaiseException):op('finish',id=jid,token=new_token,hash=digest(payload),result={})
        op('begin_send',id=jid,token=new_token,hash=digest(payload))
        op('disconnect',generation=str(uuid4()),purge=False)
        with pytest.raises(psycopg.errors.NoDataFound):op('progress',id=jid,token=token,repos=[],done=True)
        with pytest.raises(psycopg.errors.NoDataFound):op('finish',id=jid,token=new_token,hash=digest(payload),result={})
        assert op('read',id=jid)['state']=='STOPPED'
        assert not op('status')['connected']
        db.execute("INSERT INTO parser_deletions VALUES('a')")
        assert db.execute('SELECT count(*) FROM advisor_github_jobs').fetchone()[0]==0
        assert db.execute('SELECT count(*) FROM advisor_github_connections').fetchone()[0]==0


def test_collect_keeps_where_each_skill_is_used_with_same_file_features():
    import base64
    sha='a'*40
    files={'app/routes.py':b'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/x")\ndef x(): db.execute("q")\n',
           'app/main.py':b'import fastapi\n',
           'tests/test_x.py':b'import pytest\ndef test_ok(): pytest.raises(ValueError)\n'}
    blobs={f'{i:040x}':(path,content) for i,(path,content) in enumerate(files.items(),1)}
    class Client:
        def get(self,path,params=None):
            if path=='/repositories/8':return {'full_name':'org/shop','fork':False}
            if path.endswith('/commits') or path.endswith('/pulls'):return []
            if '/git/trees/' in path:return {'tree':[{'path':p,'type':'blob','mode':'100644','sha':s,'size':len(c)} for s,(p,c) in blobs.items()]}
            blob=path.rsplit('/',1)[-1]
            if blob in blobs:return {'encoding':'base64','size':len(blobs[blob][1]),'content':base64.b64encode(blobs[blob][1]).decode()}
            raise AssertionError(path)
    value=collect(Client(),{'repositoryId':8,'sha':sha},7,None)
    found={f['skill']:f for f in value['findings']}
    places=found['fastapi']['locations']
    assert places[0]=={'path':'app/routes.py','level':'implementation','features':['api','database']}
    assert {p['path'] for p in places}=={'app/routes.py','app/main.py'}
    assert found['pytest']['locations'][0]['path']=='tests/test_x.py' and 'testing' in found['pytest']['locations'][0]['features']


def test_purposes_do_not_claim_use_from_a_declared_dependency():
    from app.github_evidence import purposes
    assert purposes('redis',[{'path':'requirements.txt','level':'technology','features':[]}])==['dependency_declared']
    assert purposes('react',[{'path':'src/App.tsx','level':'implementation','features':[]}])==['ui']
    assert purposes('fastapi',[{'path':'a.py','level':'implementation','features':['authentication','api']}])==['authentication','api']


@pytest.mark.skipif(not os.getenv('ADVISOR_TEST_DSN'),reason='isolated PostgreSQL required')
def test_builder_project_evidence_sql_is_owner_scoped_and_leaves_the_fence_unchanged():
    import psycopg
    from psycopg.types.json import Jsonb
    from urllib.parse import urlparse
    target=urlparse(os.environ['ADVISOR_TEST_DSN'])
    assert target.hostname in ('localhost','127.0.0.1') and target.path=='/advisor_test'
    root=Path(__file__).resolve().parents[1]
    with psycopg.connect(os.environ['ADVISOR_TEST_DSN'],autocommit=True) as db:
        db.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public')
        for role in ('anon','authenticated','service_role'):
            if not db.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone():db.execute(f'CREATE ROLE {role}')
        db.execute('''CREATE TABLE parser_deletions(user_id text PRIMARY KEY);
          CREATE TABLE cvs(id text,user_id text,deleted_at timestamptz,document_type text,original_filename text);
          CREATE TABLE parser_revisions(id text,user_id text,cv_id text,created_at timestamptz,parent_id text,confirmed bool);
          CREATE FUNCTION parser_lock_account(text) RETURNS void LANGUAGE sql AS $$ SELECT pg_advisory_xact_lock(hashtextextended($1,0)) $$;
          CREATE FUNCTION parser_history(text,jsonb) RETURNS jsonb LANGUAGE plpgsql AS $$ BEGIN
           RETURN '{"revisionId":"rev","confirmed":true,"data":{"documentType":"cv","sourceSegments":[]}}'; END $$;
          CREATE FUNCTION matcher_history(text,jsonb) RETURNS jsonb LANGUAGE sql AS $$ SELECT '{}'::jsonb $$;''')
        for name in ('202610170001_advisor.sql','202610170002_github.sql','202610200004_builder_evidence.sql',
                     '202612070001_builder_project_evidence.sql','202612070002_builder_project_resources.sql',
                     '202612080001_builder_project_applications.sql'):
            db.execute((root/'migrations'/name).read_text(encoding='utf-8'))
        def op(action,user='a',**args):return db.execute('SELECT advisor_github(%s,%s,%s)',(user,action,Jsonb(args))).fetchone()[0]
        gen,jid,token=map(str,(uuid4(),uuid4(),uuid4()))
        op('connect',generation=gen,githubId=7,login='x',credential='cipher',expiresAt='2099-01-01T00:00:00Z')
        op('create',id=jid,connectionGeneration=gen,cvRevisionId='rev',repos=[{'repositoryId':8,'state':'QUEUED'}],generation=str(uuid4()))
        op('claim',id=jid,token=token)
        locations=[{'path':'app/routes.py','level':'contribution','features':['api']}]
        op('progress',id=jid,token=token,repos=[{'repositoryId':8,'state':'COMPLETED','name':'org/shop','sha':'a'*40,
          'project':{'description':'Shop API','path':'README.md','sha':'a'*40,'url':'https://github.com/org/shop'},
          'resources':{'httpRoutes':True,'items':[{'name':'order','evidence':[{'kind':'route','path':'app/routes.py','route':'/orders'}]}]},
          'applications':{'rabbitmq':{'role':'messaging','areas':[{'name':'order','evidence':[{'kind':'broker','path':'app/q.py'}]}]}},
          'findings':[{'id':'f1','skill':'fastapi','level':'contribution','path':'app/routes.py','locations':locations},
                      {'id':'f2','skill':'redis','level':'technology','path':'requirements.txt'}]}],done=True)
        value=db.execute('SELECT advisor_builder_project_evidence(%s,%s)',('a',jid)).fetchone()[0]
        [repo]=value['repos']
        assert repo['name']=='org/shop' and repo['project']['description']=='Shop API'
        assert repo['findings'][0]['locations']==locations and repo['findings'][1]['locations']==[]
        assert repo['resources']['items'][0]['name']=='order' and repo['resources']['httpRoutes'] is True
        assert repo['applications']['rabbitmq']['areas'][0]['name']=='order'
        with pytest.raises(psycopg.errors.NoDataFound):
            db.execute('SELECT advisor_builder_project_evidence(%s,%s)',('b',jid))
        fence=db.execute('SELECT advisor_builder_evidence(%s,%s)',('a',jid)).fetchone()[0]
        assert 'locations' not in str(fence) and 'org/shop' not in str(fence) and 'resources' not in str(fence)
        assert 'applications' not in str(fence)
        grants=db.execute("SELECT has_function_privilege('anon','advisor_builder_project_evidence(text,uuid)','EXECUTE'),"
                          "has_function_privilege('service_role','advisor_builder_project_evidence(text,uuid)','EXECUTE')").fetchone()
        assert grants==(False,True)


def test_collect_reads_route_files_first_and_stores_resource_evidence():
    import base64
    sha='a'*40
    files={'src/main/java/x/TourController.java':b'@RestController\n@RequestMapping("/api/tours")\nclass TourController { @GetMapping("/{id}") Tour get(){return null;} }',
           'src/main/java/x/BookingController.java':b'@RestController\n@RequestMapping("/api/bookings")\nclass BookingController {}',
           'src/main/java/x/util/Strings.java':b'class Strings {}'}
    blobs={f'{i:040x}':(path,content) for i,(path,content) in enumerate(files.items(),1)}
    class Client:
        def get(self,path,params=None):
            if path=='/repositories/8':return {'full_name':'org/tour-api','fork':False}
            if path.endswith('/commits') or path.endswith('/pulls'):return []
            if '/git/trees/' in path:return {'tree':[{'path':p,'type':'blob','mode':'100644','sha':s,'size':len(c)} for s,(p,c) in blobs.items()]}
            blob=path.rsplit('/',1)[-1]
            if blob in blobs:return {'encoding':'base64','size':len(blobs[blob][1]),'content':base64.b64encode(blobs[blob][1]).decode()}
            raise AssertionError(path)
    value=collect(Client(),{'repositoryId':8,'sha':sha},7,None)
    resources=value['resources']
    assert resources['httpRoutes'] is True
    assert [item['name'] for item in resources['items']]==['tour','booking']
    tour=next(item for item in resources['items'] if item['name']=='tour')
    assert {'kind':'route','path':'src/main/java/x/TourController.java','route':'/api/tours'} in tour['evidence']


def test_framework_annotations_and_routers_count_as_implementation():
    from app.github_evidence import extract
    spring = ('import org.springframework.web.bind.annotation.*;\n@RestController\n'
              'public class OrderController { @GetMapping("/orders") List<Order> all() { return null; } }')
    express = "const express = require('express');\nconst router = express.Router();\nrouter.get('/books', list);"
    imported_only = 'import org.springframework.util.StringUtils;\nclass A {}'
    level = lambda path, text, skill: {f['skill']: f['level'] for f in extract(path, text, False)}[skill]
    assert level('src/OrderController.java', spring, 'spring') == 'implementation'
    assert level('routes/book.js', express, 'express') == 'implementation'
    assert level('src/A.java', imported_only, 'spring') == 'technology'


def test_collect_stores_applications_and_raises_a_declared_database_with_entities():
    import base64
    sha='c'*40
    files={'pom.xml':b'<dependency><groupId>com.mysql</groupId><artifactId>mysql-connector-j</artifactId></dependency>'
                     b'<dependency><artifactId>spring-boot-starter-amqp</artifactId></dependency>',
           'src/main/java/x/entity/Booking.java':b'import jakarta.persistence.*;\n@Entity\npublic class Booking { }',
           'src/main/java/x/BookingConsumer.java':b'import org.springframework.amqp.rabbit.annotation.RabbitListener;\n'
                     b'@Component\nclass BookingConsumer { @RabbitListener(queues = "booking.created") void on(String b) {} }'}
    blobs={f'{i:040x}':(path,content) for i,(path,content) in enumerate(files.items(),1)}
    class Client:
        def get(self,path,params=None):
            if path=='/repositories/9':return {'full_name':'org/booking','fork':False}
            if path.endswith('/commits') or path.endswith('/pulls'):return []
            if '/git/trees/' in path:return {'tree':[{'path':p,'type':'blob','mode':'100644','sha':s,'size':len(c)} for s,(p,c) in blobs.items()]}
            blob=path.rsplit('/',1)[-1]
            if blob in blobs:return {'encoding':'base64','size':len(blobs[blob][1]),'content':base64.b64encode(blobs[blob][1]).decode()}
            raise AssertionError(path)
    value=collect(Client(),{'repositoryId':9,'sha':sha},7,None)
    apps=value['applications']
    assert [a['name'] for a in apps['mysql']['areas']]==['booking'] and apps['mysql']['role']=='database'
    assert [a['name'] for a in apps['rabbitmq']['areas']]==['booking']
    findings={f['skill']:f for f in value['findings']}
    assert findings['mysql']['level']=='implementation'
    assert findings['mysql']['locations'][0]['path']=='src/main/java/x/entity/Booking.java'
    assert findings['rabbitmq']['level']=='implementation'
