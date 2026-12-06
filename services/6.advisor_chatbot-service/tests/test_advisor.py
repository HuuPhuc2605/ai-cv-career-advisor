import json
import os
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.pipeline import GeminiClient, ProviderResponseError, build_context, validate_reply
from cvision_runtime.backend import PersistenceError


def test_guardrails_sources_and_invented_numbers():
    sources = {'cv:p1': {'kind': 'cv', 'text': 'Built React project with 2 classmates'}}
    def block(kind, text, refs):
        return {'blocks': [{'kind': kind, 'text': text, 'citations': refs}]}
    assert validate_reply(block('rewrite', 'React project with 2 classmates', ['cv:p1']), sources)
    for value in (block('cv_fact', 'React', []), block('cv_fact', 'React', ['cv:missing']),
                  block('rewrite', 'Improved speed 90%', ['cv:p1']), block('match_fact', 'score 100', ['cv:p1'])):
        with pytest.raises(ValueError):
            validate_reply(value, sources)


def test_context_bounded_and_namespaced():
    raw = {'binding': {'kind': 'cv'}, 'cv': {'data': {'sourceSegments': [
        {'sourceId': str(i), 'text': 'React ' + 'x' * 3000} for i in range(100)]}}}
    data = build_context(raw, 'React')
    assert data['truncated'] and len(json.dumps(data)) < 26000
    assert all(key.startswith('cv:') for key in data['sources'])


def test_provider_contract_no_tools_and_timeout():
    def handler(request):
        payload = json.loads(request.content)
        assert 'tools' not in payload and payload['systemInstruction']
        assert payload['generationConfig']['responseJsonSchema']['additionalProperties'] is False
        assert request.headers['x-goog-api-key'] == 'synthetic'
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {
            'parts': [{'text': '{"blocks":[{"kind":"question","text":"Your goal?","citations":[]}]}'}]}}]})
    client = GeminiClient('synthetic', 'test-model', transport=httpx.MockTransport(handler))
    assert client.generate({'question': 'hi'})['blocks'][0]['kind'] == 'question'
    client.http.close()


def test_provider_accepts_json_fence_but_still_returns_structured_data():
    def handler(_request):
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {
            'parts': [{'text': '```json\n{"blocks":[{"kind":"question","text":"Your goal?","citations":[]}]}'
                               '\n```'}]}}]})
    client = GeminiClient('synthetic', 'test-model', transport=httpx.MockTransport(handler))
    assert client.generate({'question': 'hi'})['blocks'][0]['text'] == 'Your goal?'
    client.http.close()


class FakeStore:
    def __init__(self):
        self.calls = []

    def rpc(self, name, **kwargs):
        args = kwargs.get('p_args', {})
        action = kwargs.get('p_action')
        self.calls.append((action, args))
        if action == 'claim':
            return {'cached': False, 'turn': {}}
        if action == 'context':
            return {'binding': {'kind': 'general'}}
        if action == 'read':
            return {'turns': []}
        if action == 'finish':
            return {'state': 'COMPLETED', 'reply': args['reply']}
        return {}


class FakeLLM:
    def generate(self, payload):
        return {'blocks': [{'kind': 'question', 'text': 'Bạn muốn hướng tới vị trí nào?', 'citations': []}]}


def test_api_auth_validation_and_success():
    with TestClient(create_app(FakeStore(), FakeLLM())) as client:
        assert client.get('/chat/sessions').status_code == 401
    store = FakeStore()
    with TestClient(create_app(store, FakeLLM(), lambda: 'user-a')) as client:
        assert client.post('/chat/sessions', json={'id': str(uuid4()), 'title': 'Chat',
            'context': {'kind': 'general', 'taskId': 'unexpected'}}).status_code == 422
        assert client.post('/chat/sessions', json={'id': str(uuid4()), 'title': 'Chat', 'userId': 'other'}).status_code == 422
        response = client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Tư vấn giúp mình'})
        assert response.status_code == 200 and response.json()['state'] == 'COMPLETED'


def test_failure_does_not_store_fake_reply():
    class BrokenLLM:
        def generate(self, payload):
            raise TimeoutError()
    store = FakeStore()
    with TestClient(create_app(store, BrokenLLM(), lambda: 'user-a')) as client:
        response = client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Hi'})
        assert response.status_code == 503
        assert [action for action, _ in store.calls][-1] == 'fail'
        assert not any(action == 'finish' for action, _ in store.calls)


def test_provider_model_error_is_explained_without_fake_reply():
    class MissingModel:
        def generate(self, payload):
            raise ProviderResponseError('http', 404)
    store = FakeStore()
    with TestClient(create_app(store, MissingModel(), lambda: 'user-a')) as client:
        response = client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Hi'})
    assert response.status_code == 503
    assert 'Model tư vấn Gemini' in response.json()['detail']
    assert not any(action == 'finish' for action, _ in store.calls)


@pytest.mark.parametrize('repair_succeeds', [True, False])
def test_invalid_numeric_reply_has_one_bounded_repair(repair_succeeds):
    class RepairLLM:
        calls = 0
        def generate(self, payload):
            self.calls += 1
            if self.calls == 2:
                assert 'validationFeedback' in payload
                if repair_succeeds:
                    return {'blocks': [{'kind': 'question', 'text': 'Your target role?', 'citations': []}]}
            key = next(key for key in payload['context']['sources'] if key.startswith('user:'))
            return {'blocks': [{'kind': 'self_report', 'text': '7 years of experience', 'citations': [key]}]}
    store, llm = FakeStore(), RepairLLM()
    with TestClient(create_app(store, llm, lambda: 'user-a')) as client:
        response = client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Help with my CV'})
    assert llm.calls == 2
    assert response.status_code == (200 if repair_succeeds else 503)
    assert any(action == 'finish' for action, _ in store.calls) == repair_succeeds


def test_deleted_source_during_generation_is_not_committed():
    class DeletedStore(FakeStore):
        count = 0
        def rpc(self, name, **kwargs):
            if kwargs.get('p_action') == 'context':
                self.count += 1
                if self.count == 2:
                    raise PersistenceError(404, 'P0002')
            return super().rpc(name, **kwargs)
    store = DeletedStore()
    with TestClient(create_app(store, FakeLLM(), lambda: 'user-a')) as client:
        assert client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Hi'}).status_code == 404
        assert not any(action == 'finish' for action, _ in store.calls)


def test_cached_reply_never_regenerates():
    class CachedStore(FakeStore):
        def rpc(self, name, **kwargs):
            return {'cached': True, 'turn': {'state': 'COMPLETED'}}
    class UnusedLLM:
        def generate(self, payload):
            raise AssertionError('Cached request must not call LLM')
    with TestClient(create_app(CachedStore(), UnusedLLM(), lambda: 'user-a')) as client:
        assert client.post(f'/chat/sessions/{uuid4()}/messages', json={
            'requestId': str(uuid4()), 'question': 'Hi'}).json()['state'] == 'COMPLETED'


def test_backend_signed_jwt_required_claims(monkeypatch):
    import time
    import jwt
    from types import SimpleNamespace
    from cryptography.hazmat.primitives.asymmetric import ec
    import cvision_runtime.backend as auth
    from fastapi import HTTPException
    key = ec.generate_private_key(ec.SECP256R1())
    class Keys:
        def get_signing_key_from_jwt(self, token):
            return SimpleNamespace(key=key.public_key())
    monkeypatch.setenv('SUPABASE_URL', 'https://identity.example.invalid')
    monkeypatch.setattr(auth, 'jwks', lambda: Keys())
    state = {'blocked': False, 'role': 'user'}
    monkeypatch.setattr(auth, 'backend', lambda: SimpleNamespace(rpc=lambda *a, **k: state))
    claims = {'sub': 'owner', 'iss': 'https://identity.example.invalid/auth/v1',
              'aud': 'authenticated', 'role': 'authenticated', 'exp': int(time.time()) + 60}
    assert auth.current_user('Bearer ' + jwt.encode(claims, key, algorithm='ES256')) == 'owner'
    monkeypatch.setenv('JWT_CLOCK_SKEW_SECONDS', '30')
    assert auth.current_user('Bearer ' + jwt.encode({**claims, 'iat': int(time.time()) + 10}, key, algorithm='ES256')) == 'owner'
    with pytest.raises(HTTPException):
        auth.current_user('Bearer ' + jwt.encode({**claims, 'iat': int(time.time()) + 90}, key, algorithm='ES256'))
    for changes in ({'exp': 1}, {'aud': 'wrong'}, {'iss': 'wrong'}):
        with pytest.raises(HTTPException) as error:
            auth.current_user('Bearer ' + jwt.encode({**claims, **changes}, key, algorithm='ES256'))
        assert error.value.status_code == 401
    state['blocked'] = True
    with pytest.raises(HTTPException) as blocked:
        auth.current_user('Bearer ' + jwt.encode(claims, key, algorithm='ES256'))
    assert blocked.value.status_code == 403
    def unavailable(*a, **k):
        raise auth.PersistenceError(503)
    monkeypatch.setattr(auth, 'backend', lambda: SimpleNamespace(rpc=unavailable))
    with pytest.raises(HTTPException) as outage:
        auth.current_user('Bearer ' + jwt.encode(claims, key, algorithm='ES256'))
    assert outage.value.status_code == 503


@pytest.mark.skipif(not os.getenv('ADVISOR_TEST_DSN'), reason='isolated PostgreSQL required')
def test_real_postgres_contracts_claim_retry_delete_and_sources():
    import psycopg
    from psycopg.types.json import Jsonb
    from urllib.parse import urlparse
    target = urlparse(os.environ['ADVISOR_TEST_DSN'])
    assert target.hostname in ('localhost', '127.0.0.1') and target.path == '/advisor_test', 'Dedicated local advisor_test DB required'
    root = Path(__file__).resolve().parents[3]
    with psycopg.connect(os.environ['ADVISOR_TEST_DSN'], autocommit=True) as db:
        db.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public')
        for role in ('anon', 'authenticated', 'service_role'):
            if not db.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (role,)).fetchone():
                db.execute(f'CREATE ROLE {role}')
        # Minimal upstream tables; execute actual owner read contracts below.
        db.execute('''CREATE TABLE cvs(id text PRIMARY KEY,user_id text,deleted_at timestamptz,
          document_type text,original_filename text,uploaded_at timestamptz DEFAULT now());
          CREATE TABLE parser_revisions(id text PRIMARY KEY,cv_id text,user_id text,parent_id text,
          data jsonb,confirmed boolean,created_at timestamptz DEFAULT now());
          CREATE TABLE parser_deletions(user_id text PRIMARY KEY);
          CREATE TABLE parser_jobs(id text,user_id text,cv_id text,task_id text,attempt int,state text,
          created_at timestamptz,result jsonb);
          CREATE TABLE workflows(id text PRIMARY KEY,user_id text,deleted_at timestamptz,current_state text,
          retry_count int,started_at timestamptz DEFAULT now());
          CREATE TABLE workflow_jd_inputs(task_id text,cv_revision_id text,jd_revision_id text,reference_id text);
          CREATE TABLE matcher_catalog_versions(id text,title text);
          CREATE TABLE matcher_jd_runs(task_id text,state text,result jsonb,error_code text,attempt int);
          CREATE FUNCTION parser_lock_account(text) RETURNS void LANGUAGE sql AS
          $$ SELECT pg_advisory_xact_lock(hashtextextended($1,0)) $$;''')
        db.execute((root/'services/4.document_parser-service/migrations/202610150007_history.sql').read_text(encoding='utf-8'))
        matcher_sql = (root/'services/5.matching_gap-analysis/migrations/202610120001_jd_matching.sql').read_text(encoding='utf-8')
        read_fn = matcher_sql.split('CREATE OR REPLACE FUNCTION public.matcher_jd_read')[1].split('CREATE OR REPLACE FUNCTION public.matcher_jd_health')[0]
        db.execute('CREATE OR REPLACE FUNCTION public.matcher_jd_read'+read_fn)
        db.execute((root/'services/5.matching_gap-analysis/migrations/202610150004_history.sql').read_text(encoding='utf-8'))
        db.execute((root/'services/6.advisor_chatbot-service/migrations/202610170001_advisor.sql').read_text(encoding='utf-8'))

        def op(action, user='a', **args):
            return db.execute('SELECT advisor_operation(%s,%s,%s)', (user, action, Jsonb(args))).fetchone()[0]

        class SqlStore:
            def rpc(self, name, **kwargs):
                # Separate connection per request just like PostgREST's transaction.
                with psycopg.connect(os.environ['ADVISOR_TEST_DSN'], autocommit=True) as connection:
                    return connection.execute('SELECT advisor_operation(%s,%s,%s)',
                        (kwargs['p_user_id'], kwargs['p_action'], Jsonb(kwargs['p_args']))).fetchone()[0]
        with TestClient(create_app(SqlStore(), FakeLLM(), lambda: 'a')) as client:
            api_sid, api_rid = str(uuid4()), str(uuid4())
            assert client.post('/chat/sessions', json={'id': api_sid, 'title': 'API real SQL'}).status_code == 201
            body = {'requestId': api_rid, 'question': 'Tôi nên bắt đầu từ đâu?'}
            first = client.post(f'/chat/sessions/{api_sid}/messages', json=body)
            assert first.status_code == 200 and first.json()['state'] == 'COMPLETED'
            assert client.post(f'/chat/sessions/{api_sid}/messages', json=body).json() == first.json()
            assert len(client.get(f'/chat/sessions/{api_sid}').json()['turns']) == 1
            assert client.delete(f'/chat/sessions/{api_sid}').json()['deleted']

        sid, rid, token = map(str, (uuid4(), uuid4(), uuid4()))
        op('create', id=sid, title='General', context={'kind': 'general'})
        with pytest.raises(psycopg.errors.NoDataFound):
            op('read', user='b', sessionId=sid)
        args = dict(sessionId=sid, requestId=rid, token=token)
        assert not op('claim', **args, question='Hi', language='vi')['cached']
        with pytest.raises(psycopg.errors.RaiseException):
            op('claim', **args, question='Hi', language='vi')
        with pytest.raises(psycopg.errors.RaiseException):
            op('finish', **{**args, 'token': str(uuid4())}, reply={})
        op('fail', **args, errorCode='RESPONSE_UNAVAILABLE')
        op('claim', **args, question='Hi', language='vi')
        op('finish', **args, reply={'blocks': []})
        assert op('claim', **args, question='Hi', language='vi')['cached']
        with pytest.raises(psycopg.errors.UniqueViolation):
            op('claim', **args, question='Different', language='vi')
        assert len(op('read', sessionId=sid)['turns']) == 1
        op('delete', sessionId=sid)
        with pytest.raises(psycopg.errors.NoDataFound):
            op('finish', **args, reply={})
        db.execute("INSERT INTO cvs VALUES('cv','a',NULL,'cv','CV',now())")
        data = {'documentType': 'cv', 'sourceSegments': [{'sourceId': 'p1', 'text': 'React project'}]}
        db.execute("INSERT INTO parser_revisions(id,cv_id,user_id,parent_id,data,confirmed) VALUES('rev','cv','a','job',%s,true)", (Jsonb(data),))
        op('create', id=sid, title='CV', context={'kind': 'cv', 'cvRevisionId': 'rev'})
        assert op('context', sessionId=sid)['cv']['data'] == data
        db.execute("INSERT INTO cvs VALUES('jd','a',NULL,'jd','JD',now())")
        db.execute("INSERT INTO parser_revisions(id,cv_id,user_id,parent_id,data,confirmed) VALUES('jdrev','jd','a','jdjob',%s,true)",
                   (Jsonb({'documentType': 'jd', 'sourceSegments': [{'sourceId': 'j1', 'text': 'Python'}]}),))
        result = {'score': 0, 'scoreVersion': 'verified-evidence-v2', 'requirements': [
            {'id': 'r1', 'description': 'Python', 'outcome': 'not_evidenced', 'evidence': [], 'reason': 'No evidence'}]}
        for task, jd, ref in [('match-jd', 'jdrev', None), ('match-career', None, 'catalog-v1')]:
            db.execute("INSERT INTO workflows(id,user_id,current_state,retry_count) VALUES(%s,'a','COMPLETED',0)", (task,))
            db.execute('INSERT INTO workflow_jd_inputs VALUES(%s,%s,%s,%s)', (task, 'rev', jd, ref))
            db.execute("INSERT INTO matcher_jd_runs VALUES(%s,'COMPLETED',%s,NULL,0)", (task, Jsonb(result)))
            match_sid = str(uuid4())
            created = op('create', id=match_sid, title=task, context={'kind': 'matching', 'taskId': task})
            assert created['context']['jdRevisionId'] == jd
            assert op('context', sessionId=match_sid)['matching']['match']['result'] == result
            with pytest.raises(psycopg.errors.NoDataFound):
                op('create', user='b', id=str(uuid4()), title=task, context={'kind': 'matching', 'taskId': task})
        # A task result changing can never silently change an existing chat context.
        db.execute("UPDATE matcher_jd_runs SET result='{}' WHERE task_id='match-career'")
        with pytest.raises(psycopg.errors.InvalidParameterValue):
            op('context', sessionId=match_sid)
        # Real concurrent connections: exactly one claim wins for the same session.
        from concurrent.futures import ThreadPoolExecutor
        def race(_):
            with psycopg.connect(os.environ['ADVISOR_TEST_DSN'], autocommit=True) as other:
                try:
                    value = other.execute('SELECT advisor_operation(%s,%s,%s)', ('a', 'claim', Jsonb({
                        'sessionId': sid, 'requestId': str(uuid4()), 'token': str(uuid4()), 'question': 'Race', 'language': 'vi'}))).fetchone()[0]
                    return value['cached'] is False
                except psycopg.errors.RaiseException:
                    return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sum(pool.map(race, range(2))) == 1
        db.execute("UPDATE advisor_turns SET lease_until=now()-interval '1 second' WHERE session_id=%s", (sid,))
        assert op('read', sessionId=sid)['turns'][-1]['state'] == 'FAILED'
        db.execute("UPDATE cvs SET deleted_at=now() WHERE id='cv'")
        with pytest.raises(psycopg.errors.NoDataFound):
            op('context', sessionId=sid)
        db.execute("INSERT INTO parser_deletions VALUES('a')")
        assert db.execute('SELECT count(*) FROM advisor_sessions').fetchone()[0] == 0
