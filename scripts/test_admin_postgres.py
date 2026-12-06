"""Real PostgreSQL integration. Only the dedicated loopback admin-test container is used."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import json
import psycopg
import pytest
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
DSN = 'host=127.0.0.1 port=55439 user=postgres password=admin_local_fixture'
A = '11111111-1111-4111-8111-111111111111'
B = '22222222-2222-4222-8222-222222222222'
U = '33333333-3333-4333-8333-333333333333'


@pytest.fixture(scope='module')
def database():
    name = 'admin_test_' + uuid4().hex[:10]
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute('CREATE DATABASE ' + name)
    dsn = DSN + ' dbname=' + name
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("""DO $$ BEGIN CREATE ROLE anon NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        DO $$ BEGIN CREATE ROLE authenticated NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        DO $$ BEGIN CREATE ROLE service_role NOLOGIN BYPASSRLS; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        CREATE SCHEMA auth; GRANT USAGE ON SCHEMA auth,public TO authenticated,anon,service_role;
        CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
        CREATE FUNCTION auth.role() RETURNS text LANGUAGE sql AS $$ SELECT current_setting('request.jwt.claim.role',true) $$;
        CREATE TABLE auth.users(id uuid PRIMARY KEY,email text,email_confirmed_at timestamptz,is_anonymous boolean DEFAULT false,created_at timestamptz DEFAULT now());
        CREATE TABLE public.skills(id varchar(100) PRIMARY KEY,name text NOT NULL,category text,description text);
        CREATE TABLE public.parser_jobs(id text PRIMARY KEY,state text);
        CREATE TABLE public.advisor_sessions(id uuid PRIMARY KEY);
        CREATE TABLE public.advisor_turns(id bigint PRIMARY KEY,state text);
        """)
        prereq = (ROOT/'services/5.matching_gap-analysis/tests/integration/prerequisites.sql').read_text(encoding='utf-8-sig')
        prereq = '\n'.join(line for line in prereq.splitlines() if not line.startswith(('CREATE ROLE ', 'GRANT service_role TO')))
        c.execute(prereq)
        paths = [
            'services/3.user-service/supabase/migrations/202610020001_profiles_consents.sql',
            'services/3.user-service/supabase/migrations/202610190002_admin.sql',
            'services/2.workflow-orchestrator/supabase/migrations/202610120005_jd_matching.sql',
            'services/5.matching_gap-analysis/migrations/202610120001_jd_matching.sql',
            'services/5.matching_gap-analysis/migrations/202610140002_catalog.sql',
            'services/2.workflow-orchestrator/supabase/migrations/202610140006_matching_modes.sql',
            'services/5.matching_gap-analysis/migrations/202610140003_runtime.sql',
            'services/5.matching_gap-analysis/migrations/202610190005_admin.sql',
            'services/2.workflow-orchestrator/supabase/migrations/202610190008_admin.sql',
            'services/4.document_parser-service/migrations/202610190008_admin.sql',
            'services/6.advisor_chatbot-service/migrations/202610190003_admin.sql',
        ]
        for path in paths:
            c.execute((ROOT/path).read_text(encoding='utf-8-sig'))
        for uid in (A,B,U):
            c.execute("INSERT INTO auth.users(id,email,email_confirmed_at) VALUES(%s,%s,now())", (uid,uid[:8]+'@example.invalid'))
        c.execute("INSERT INTO user_access_controls(user_id,role) VALUES(%s,'admin'),(%s,'admin')", (A,B))
        c.execute("INSERT INTO skills(id,name) VALUES('python','Python')")
    yield dsn
    # Keep test DB for review; never drop a database supplied by environment/user.


def call(dsn, actor, operation, args=None, matcher=False):
    with psycopg.connect(dsn) as c:
        c.execute("SELECT set_config('request.jwt.claim.sub',%s,true),set_config('request.jwt.claim.role',%s,true)",
                  (actor,'service_role' if matcher else 'authenticated'))
        if matcher:
            c.execute('SET LOCAL ROLE service_role')
            return c.execute('SELECT matcher_admin(%s,%s,%s)',(actor,operation,Jsonb(args or {}))).fetchone()[0]
        c.execute('SET LOCAL ROLE authenticated')
        return c.execute('SELECT user_admin(%s,%s)',(operation,Jsonb(args or {}))).fetchone()[0]


def test_access_and_atomic_audit(database):
    assert call(database,A,'list')['total']==3
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(database,U,'list')
    change={'userId':U,'role':'user','blocked':True,'expectedVersion':0,'reason':'Synthetic test'}
    assert call(database,A,'update',change)['blocked']
    with psycopg.connect(database) as c:
        c.execute("SELECT set_config('request.jwt.claim.role','service_role',true)")
        assert c.execute('SELECT user_access(%s)',(U,)).fetchone()[0]['blocked']
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'update',change)
    assert len(call(database,A,'audit')['items'])==1
    change.update(blocked=False,expectedVersion=1)
    call(database,A,'update',change)
    assert call(database,A,'stats')['blocked']==0


def test_last_admin_concurrent_and_direct_grants(database):
    def demote(actor,target):
        try:
            return call(database,actor,'update',{'userId':target,'role':'user','blocked':False,'expectedVersion':1,'reason':'Race test'})
        except psycopg.Error:
            return None
    with ThreadPoolExecutor(2) as pool:
        outputs=list(pool.map(lambda p:demote(*p),[(A,B),(B,A)]))
    assert sum(v is not None for v in outputs)==1
    with psycopg.connect(database, autocommit=True) as c:
        assert c.execute("SELECT count(*) FROM user_access_controls WHERE role='admin' AND NOT blocked").fetchone()[0]==1
        c.execute("UPDATE user_access_controls SET role='admin',version=1 WHERE user_id IN(%s,%s)",(A,B))
    for role in ('anon','authenticated','service_role'):
        with psycopg.connect(database) as c:
            c.execute('SET LOCAL ROLE '+role)
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                c.execute("UPDATE user_access_controls SET role='admin'")
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'update',{'userId':A,'role':'admin','blocked':True,'expectedVersion':1,'reason':'Self lock'})


def source_args():
    return {'reason':'Synthetic source', 'payload':{'careerId':'synthetic_backend','title':'Synthetic Backend',
     'sourceKind':'catalog','language':'en','sourceUri':'https://example.invalid/source','collectedAt':'2026-10-01T00:00:00Z',
     'level':'reference','requirements':[{'description':'Python required','skillId':'python','relationType':'ESSENTIAL'}]},
     'data':{'documentType':'jd','skills':['Python'],'sourceSegments':[{'sourceId':'s','text':'Python required'}],
     'requirements':[{'description':'Python required','evidence':[{'sourceId':'s','quote':'Python required'}]}]}}


def test_catalog_lifecycle_immutable_and_withdraw(database):
    first=call(database,A,'create',source_args(),True)
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'publish',{'id':first['id'],'expectedVersion':1,'reason':'Too early'},True)
    approved=call(database,A,'approve',{'id':first['id'],'expectedVersion':1,'reason':'Review'},True)
    published=call(database,A,'publish',{'id':first['id'],'expectedVersion':approved['edit_version'],'reason':'Publish'},True)
    assert published['status']=='published'
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'save',{**source_args(),'id':first['id'],'expectedVersion':3},True)
    assert call(database,A,'catalog',{},True)['total']==1
    second=call(database,A,'create',source_args(),True)
    assert second['version']==2
    call(database,A,'approve',{'id':second['id'],'expectedVersion':1,'reason':'Review'},True)
    call(database,A,'publish',{'id':second['id'],'expectedVersion':2,'reason':'Publish'},True)
    call(database,A,'withdraw',{'id':second['id'],'expectedVersion':3,'reason':'Withdraw'},True)
    with psycopg.connect(database) as c:
        assert c.execute('SELECT matcher_catalog_list()').fetchone()[0]==[]
        snapshots=c.execute('SELECT data FROM matcher_catalog_versions ORDER BY version').fetchall()
        assert len(snapshots)==2 and snapshots[0][0]==snapshots[1][0]==source_args()['data']
        with pytest.raises(psycopg.errors.UniqueViolation):
            c.execute('DELETE FROM matcher_catalog_versions')
    skill=call(database,A,'skill.update',{'id':'python','payload':{'name':'Python new','disabled':True},'reason':'Stop','expectedVersion':0},True)
    assert skill['version']==1
    assert call(database,A,'skills',{},True)['items'][0]['disabled']
    assert len(call(database,A,'audit',{},True)['items'])>=7


def test_owner_statistics(database):
    with psycopg.connect(database) as c:
        c.execute("SELECT set_config('request.jwt.claim.role','service_role',true)")
        c.execute('SET LOCAL ROLE service_role')
        for owner in ('parser','workflow','advisor'):
            assert isinstance(c.execute('SELECT '+owner+'_admin_stats(%s)',(A,)).fetchone()[0],dict)


def test_blocked_rls_and_unverified_admin_cannot_lock_out_system(database):
    unverified='44444444-4444-4444-8444-444444444444'
    with psycopg.connect(database) as c:
        c.execute('INSERT INTO auth.users(id,email) VALUES(%s,%s)',(unverified,'unverified@example.invalid'))
        c.execute('INSERT INTO profiles(id,full_name) VALUES(%s,%s)',(U,'Synthetic'))
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'update',{'userId':unverified,'role':'admin','blocked':False,'expectedVersion':0,'reason':'Verify first'})
    call(database,A,'update',{'userId':U,'role':'user','blocked':True,'expectedVersion':2,'reason':'Synthetic block'})
    with psycopg.connect(database) as c:
        c.execute("SELECT set_config('request.jwt.claim.sub',%s,true),set_config('request.jwt.claim.role','authenticated',true)",(U,))
        c.execute('SET LOCAL ROLE authenticated')
        assert c.execute('SELECT * FROM profiles').fetchall()==[]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute('INSERT INTO training_consents(user_id,granted) VALUES(%s,true)',(U,))


def test_withdrawn_source_rejects_new_workflow_but_keeps_pinned_claim(database):
    args=source_args();args['payload']['careerId']='pinned_backend';args['payload']['requirements'][0].pop('skillId')
    first=call(database,A,'create',args,True)
    call(database,A,'approve',{'id':first['id'],'expectedVersion':1,'reason':'Review'},True)
    call(database,A,'publish',{'id':first['id'],'expectedVersion':2,'reason':'Publish'},True)
    with psycopg.connect(database) as c:
        c.execute("INSERT INTO cvs(id,user_id) VALUES('cv_pin',%s)",(A,))
        c.execute("INSERT INTO parser_revisions(id,cv_id,user_id,confirmed,data) VALUES('rev_pin','cv_pin',%s,true,%s)",
                  (A,Jsonb({'documentType':'cv','sourceSegments':[{'sourceId':'c','text':'Python'}],'skills':['Python']})))
        c.execute('SELECT workflow_reference_create(%s,%s,%s,%s)',('task_pin',A,'rev_pin',first['id']))
    call(database,A,'withdraw',{'id':first['id'],'expectedVersion':3,'reason':'Withdraw'},True)
    with psycopg.connect(database) as c:
        claim=c.execute('SELECT matcher_jd_claim(%s,0,%s)',('task_pin','lease')).fetchone()[0]
        assert claim['jd']==args['data']
        result={'score':100,'requirements':[],'reference':{'id':first['id'],'version':1}}
        assert c.execute('SELECT matcher_jd_finish(%s,%s,%s,NULL)',('task_pin','lease',Jsonb(result))).fetchone()[0]
        assert c.execute('SELECT matcher_jd_read(%s,%s)',('task_pin',A)).fetchone()[0]['result']==result
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute('SELECT workflow_reference_create(%s,%s,%s,%s)',('task_new',A,'rev_pin',first['id']))


def test_draft_save_and_skill_disable_before_publish(database):
    call(database,A,'skill.update',{'id':'python','payload':{'name':'Python','disabled':False},'reason':'Enable','expectedVersion':1},True)
    args=source_args();args['payload']['careerId']='draft_backend'
    draft=call(database,A,'create',args,True)
    args['payload']['title']='Updated synthetic title'
    saved=call(database,A,'save',{**args,'id':draft['id'],'expectedVersion':1},True)
    assert saved['payload']['title']=='Updated synthetic title'
    call(database,A,'approve',{'id':draft['id'],'expectedVersion':2,'reason':'Review'},True)
    call(database,A,'skill.update',{'id':'python','payload':{'name':'Python','disabled':True},'reason':'Disable','expectedVersion':2},True)
    before=len(call(database,A,'audit',{},True)['items'])
    with pytest.raises(psycopg.errors.UniqueViolation):
        call(database,A,'publish',{'id':draft['id'],'expectedVersion':3,'reason':'No inactive skills'},True)
    assert len(call(database,A,'audit',{},True)['items'])==before

