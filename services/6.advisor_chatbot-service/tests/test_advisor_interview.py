"""Mock interview mode (wave 2): server-owned interview state over the agent tools."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.interview import INTERVIEW_RULES, check_interview_reply, interview_plan
from app.main import Context, create_app
from app.pipeline import InterviewAdvice
from tests.test_advisor_agent import BINDING, ScriptedLLM, Store

INTERVIEW = {**BINDING, 'interview': {'questionCount': 3}}
QUESTION = {'kind': 'question', 'text': 'Trong repo demo/shop, vì sao bạn dùng RabbitMQ cho order?',
            'citations': ['gh:gh1:8:app:rabbitmq']}


def turn(state, score=None, final=False, n=1):
    return {'state': 'COMPLETED', 'question': 'a', 'request_id': str(uuid4()),
            'reply': {'blocks': [], 'interview': {'step': state, 'questionNumber': n, 'score': score, 'final': final}}}


class InterviewStore(Store):
    def __init__(self, history=()):
        super().__init__()
        self.history = list(history)

    def rpc(self, name, **kwargs):
        action = kwargs.get('p_action')
        if action == 'context':
            return {'binding': INTERVIEW}
        if action == 'read':
            return {'turns': self.history}
        return super().rpc(name, **kwargs)


def run(llm, history=()):
    store = InterviewStore(history)
    app = create_app(store=store, llm=llm, identity=lambda: 'user-1')
    with TestClient(app) as client:
        reply = client.post(f'/chat/sessions/{uuid4()}/messages', json={'requestId': str(uuid4()), 'question': 'Redis là gì...'})
    return reply, store


def test_context_accepts_interview_only_for_agent_with_a_cv():
    ok = Context(kind='agent', sources={'cvRevisionIds': ['rev_a']}, interview={'questionCount': 5})
    assert ok.interview.questionCount == 5
    for bad in ({'kind': 'agent', 'sources': {'githubJobIds': [str(uuid4())]}, 'interview': {'questionCount': 5}},  # no CV
                {'kind': 'agent', 'sources': {'cvRevisionIds': ['rev_a']}, 'interview': {'questionCount': 2}},
                {'kind': 'agent', 'sources': {'cvRevisionIds': ['rev_a']}, 'interview': {'questionCount': 11}},
                {'kind': 'cv', 'cvRevisionId': 'rev_a', 'interview': {'questionCount': 5}}):
        with pytest.raises(ValidationError):
            Context(**bad)


def test_plan_follows_completed_turns_and_ends_after_the_summary():
    assert interview_plan(BINDING, []) is None
    # Odd questions ask how a technology was applied in the candidate's project, even ones the concept.
    assert interview_plan(INTERVIEW, []) == {'step': 'ask', 'questionNumber': 1, 'total': 3, 'focus': 'applied'}
    one = [turn('ask')]
    assert interview_plan(INTERVIEW, one)['step'] == 'evaluate_and_ask'
    assert interview_plan(INTERVIEW, one)['questionNumber'] == 2 and interview_plan(INTERVIEW, one)['focus'] == 'concept'
    assert interview_plan(INTERVIEW, one + [turn('evaluate_and_ask', 3, n=2)])['focus'] == 'applied'
    failed = {'state': 'FAILED', 'reply': None}
    three = [turn('ask'), failed, turn('evaluate_and_ask', 3, n=2), turn('evaluate_and_ask', 4, n=3)]
    assert interview_plan(INTERVIEW, three) == {'step': 'evaluate_and_finish', 'answeredQuestion': 3, 'total': 3}
    assert interview_plan(INTERVIEW, three + [turn('evaluate_and_finish', 5, final=True)])['step'] == 'finished'


def test_reply_check_enforces_score_and_single_last_question():
    advice = {'kind': 'advice', 'text': 'Tốt.', 'citations': []}
    ask = {'step': 'evaluate_and_ask', 'answeredQuestion': 1, 'questionNumber': 2, 'total': 3}
    state = check_interview_reply({'score': 4}, {'blocks': [advice, QUESTION]}, ask)
    assert state['score'] == 4 and state['questionNumber'] == 2 and not state['final']
    for value, blocks in (({'score': None}, [advice, QUESTION]), ({'score': 9}, [advice, QUESTION]),
                          ({'score': True}, [advice, QUESTION]), ({'score': 3}, [QUESTION, advice]),
                          ({'score': 3}, [advice, QUESTION, QUESTION]), ({'score': 3}, [advice])):
        with pytest.raises(ValueError):
            check_interview_reply(value, {'blocks': blocks}, ask)
    first = check_interview_reply({'score': 5}, {'blocks': [QUESTION]}, {'step': 'ask', 'questionNumber': 1, 'total': 3})
    assert first['score'] is None  # nothing answered yet
    finish = {'step': 'evaluate_and_finish', 'answeredQuestion': 3, 'total': 3}
    assert check_interview_reply({'score': 2}, {'blocks': [advice]}, finish)['final'] is True
    with pytest.raises(ValueError):
        check_interview_reply({'score': 2}, {'blocks': [advice, QUESTION]}, finish)


def test_first_turn_reads_repo_and_asks_a_cited_question():
    llm = ScriptedLLM([[{'name': 'get_cv', 'args': {'source': 'cv1'}},
                        {'name': 'get_project_evidence', 'args': {'source': 'gh1'}}], []],
                      [{'score': None, 'blocks': [{'kind': 'advice', 'text': 'Chào bạn, bắt đầu nhé.', 'citations': []}, QUESTION]}])
    reply, store = run(llm)
    assert reply.status_code == 200, reply.text
    saved = store.finished
    assert saved['interview'] == {'step': 'ask', 'total': 3, 'final': False, 'questionNumber': 1,
                                  'answeredQuestion': None, 'score': None, 'focus': 'applied'}
    assert saved['blocks'][-1]['kind'] == 'question' and 'gh:gh1:8:app:rabbitmq' in saved['sources']
    assert llm.rules == [INTERVIEW_RULES] and llm.payload['interview']['step'] == 'ask'
    assert llm.payload['interview']['focus'] == 'applied' and 'applied' in INTERVIEW_RULES
    # The tool loop also knows it is planning an interview question.
    assert json.loads(llm.contents[0][0]['parts'][0]['text'])['interview']['questionNumber'] == 1


def test_answer_is_scored_and_a_missing_score_is_retried():
    history = [turn('ask')]
    unscored = {'score': None, 'blocks': [{'kind': 'advice', 'text': 'Thiếu ý.', 'citations': []}, QUESTION]}
    scored = {'score': 3, 'blocks': [{'kind': 'advice', 'text': 'Đúng ý chính, thiếu TTL.', 'citations': []}, QUESTION]}
    llm = ScriptedLLM([[{'name': 'get_project_evidence', 'args': {'source': 'gh1'}}], []], [unscored, scored])
    reply, store = run(llm, history)
    assert reply.status_code == 200, reply.text
    assert store.finished['interview']['score'] == 3 and store.finished['interview']['questionNumber'] == 2
    assert 'Interview' in llm.payload['validationFeedback']


def test_final_turn_summarises_with_previous_scores():
    history = [turn('ask'), turn('evaluate_and_ask', 3, n=2), turn('evaluate_and_ask', 4, n=3)]
    summary = {'score': 4, 'blocks': [{'kind': 'advice', 'text': 'Điểm mạnh: giải thích rõ. Cần luyện: thiết kế cache.', 'citations': []}]}
    llm = ScriptedLLM([[]], [summary])
    reply, store = run(llm, history)
    assert reply.status_code == 200, reply.text
    assert store.finished['interview']['final'] is True
    assert llm.payload['interview']['previousScores'] == [3, 4]


def test_after_the_summary_the_session_is_a_normal_agent_chat():
    history = [turn('ask'), turn('evaluate_and_finish', 4, final=True)]
    llm = ScriptedLLM([[]], [{'blocks': [{'kind': 'advice', 'text': 'Bạn có thể luyện thêm Redis.', 'citations': []}]}])
    reply, store = run(llm, history)
    assert reply.status_code == 200, reply.text
    assert 'interview' not in store.finished and llm.rules[0] != INTERVIEW_RULES


def test_interview_schema_allows_null_score_and_bounds_it():
    assert InterviewAdvice.model_validate({'score': None, 'blocks': [QUESTION]}).score is None
    with pytest.raises(ValidationError):
        InterviewAdvice.model_validate({'score': 6, 'blocks': [QUESTION]})


def test_stale_or_invented_question_keys_are_dropped_and_the_answer_is_citable():
    # Gemini repeats a key from an earlier turn that this turn's tools did not read.
    history = [turn('ask')]
    stale = {**QUESTION, 'citations': ['gh:gh1:3:app:mysql', 'gh:gh1:8:app:rabbitmq']}
    answer = {'score': 4, 'blocks': [{'kind': 'advice', 'text': 'Giải thích đúng luồng.', 'citations': ['cv:cv1:old']}, stale]}
    llm = ScriptedLLM([[{'name': 'get_project_evidence', 'args': {'source': 'gh1'}}], []], [answer])
    reply, store = run(llm, history)
    assert reply.status_code == 200, reply.text
    assert store.finished['blocks'][0]['citations'] == []
    assert store.finished['blocks'][-1]['citations'] == ['gh:gh1:8:app:rabbitmq']
    # The candidate's own answer is offered as a citable self report.
    assert any(key.startswith('user:') for key in llm.payload['context']['sources'])


def test_an_invented_key_on_a_fact_block_is_still_rejected():
    history = [turn('ask')]
    bad = {'score': 3, 'blocks': [{'kind': 'cv_fact', 'text': 'CV ghi MySQL.', 'citations': ['cv:cv1:none']}, QUESTION]}
    llm = ScriptedLLM([[{'name': 'get_project_evidence', 'args': {'source': 'gh1'}}], []], [bad, bad])
    reply, _ = run(llm, history)
    assert reply.status_code == 503 and 'kiểm tra dẫn chứng' in reply.json()['detail']


class ListStore:
    def __init__(self, migrated=True):
        self.calls, self.migrated = [], migrated
        self.sessions = [{'id': 's1', 'context': {'kind': 'agent', 'interview': {'questionCount': 3}}},
                         {'id': 's2', 'context': {'kind': 'general'}}]

    def rpc(self, name, **kwargs):
        from cvision_runtime.backend import PersistenceError
        self.calls.append((name, kwargs))
        if name == 'advisor_list_sessions':
            if not self.migrated:
                raise PersistenceError(404, 'PGRST202')
            return {'items': self.sessions[:1] if kwargs['p_mode'] == 'interview' else self.sessions[1:]}
        return {'items': self.sessions}


@pytest.mark.parametrize('migrated', [True, False])
def test_sessions_are_listed_by_mode_with_a_fallback_before_the_migration(migrated):
    store = ListStore(migrated)
    app = create_app(store=store, llm=ScriptedLLM([], []), identity=lambda: 'user-1')
    with TestClient(app) as client:
        interviews = client.get('/chat/sessions?mode=interview').json()['items']
        chats = client.get('/chat/sessions?mode=chat').json()['items']
        legacy = client.get('/chat/sessions').json()['items']
        assert client.get('/chat/sessions?mode=other').status_code == 422
    assert [s['id'] for s in interviews] == ['s1'] and [s['id'] for s in chats] == ['s2'] and len(legacy) == 2
    if migrated:
        assert store.calls[0] == ('advisor_list_sessions', {'p_user_id': 'user-1', 'p_mode': 'interview', 'p_before': None, 'p_limit': 20})
