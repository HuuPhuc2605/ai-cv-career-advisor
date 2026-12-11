"""Voice answers for mock interviews (voice wave 2): speech to text, audio never stored."""
import base64
import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main as advisor_main
from app.main import create_app
from app.pipeline import GeminiClient, ProviderResponseError, TRANSCRIBE_RULES
from cvision_runtime.backend import PersistenceError

AUDIO = b'\x1aE\xdf\xa3' + b'\x00' * 4096  # webm magic + padding; the fake model never decodes it
INTERVIEW = {'kind': 'agent', 'interview': {'questionCount': 3}, 'sources': {'cvRevisionIds': ['rev_a']}}


class SessionStore:
    def __init__(self, context=INTERVIEW, owner='user-1'):
        self.context, self.owner, self.calls = context, owner, []

    def rpc(self, name, **kwargs):
        self.calls.append((name, kwargs.get('p_action')))
        if kwargs.get('p_user_id') != self.owner:
            raise PersistenceError(400, 'P0002')  # another user's session looks missing
        return {'session': {'id': kwargs['p_args']['sessionId'], 'context': self.context}, 'turns': []}


class FakeLLM:
    def __init__(self, results):
        self.results, self.calls = list(results), []

    def transcribe(self, audio, mime, language):
        self.calls.append((len(audio), mime, language))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def post(llm, store=None, body=AUDIO, content_type='audio/webm;codecs=opus', user='user-1', language='vi'):
    app = create_app(store=store or SessionStore(), llm=llm, identity=lambda: user)
    with TestClient(app) as client:
        return client.post(f'/chat/sessions/{uuid4()}/transcriptions?language={language}', content=body,
                           headers={'Content-Type': content_type})


def test_a_recorded_answer_is_transcribed_for_the_session_owner():
    llm = FakeLLM(['Ờ, em dùng Redis để cache giỏ hàng.'])
    reply = post(llm)
    assert reply.status_code == 200, reply.text
    assert reply.json() == {'text': 'Ờ, em dùng Redis để cache giỏ hàng.', 'language': 'vi'}
    assert llm.calls == [(len(AUDIO), 'audio/webm', 'vi')]


@pytest.mark.parametrize('kwargs, status', [
    ({'content_type': 'video/webm'}, 415),
    ({'content_type': 'application/json'}, 415),
    ({'body': b'\x00' * 100}, 422),
    ({'body': b'\x00' * (2 * 1024 * 1024 + 1)}, 413),
    ({'language': 'fr'}, 422),
])
def test_bad_audio_is_rejected_before_gemini(kwargs, status):
    llm = FakeLLM([])
    assert post(llm, **kwargs).status_code == status
    assert llm.calls == []


def test_only_the_owner_of_an_interview_session_can_transcribe():
    llm = FakeLLM([])
    assert post(llm, store=SessionStore(owner='someone-else')).status_code == 404
    chat = post(llm, store=SessionStore(context={'kind': 'general'}))
    assert chat.status_code == 409 and 'phỏng vấn' in chat.json()['detail']
    assert llm.calls == []


def test_overload_is_retried_then_reported_and_silence_is_explained(monkeypatch):
    monkeypatch.setattr(advisor_main, 'OVERLOAD_BACKOFF_SECONDS', (0.0, 0.0))
    retried = FakeLLM([ProviderResponseError('http', 503), 'Em dùng JWT.'])
    assert post(retried).json()['text'] == 'Em dùng JWT.' and len(retried.calls) == 2
    busy = post(FakeLLM([ProviderResponseError('http', 503)] * 3))
    assert busy.status_code == 503 and 'quá tải' in busy.json()['detail']
    quota = post(FakeLLM([ProviderResponseError('http', 429)]))
    assert quota.status_code == 503 and 'hạn mức' in quota.json()['detail']
    silent = post(FakeLLM(['']))
    assert silent.status_code == 422 and 'Không nghe rõ' in silent.json()['detail']


def test_transcriptions_are_rate_limited_per_user(monkeypatch):
    monkeypatch.setattr(advisor_main, 'TRANSCRIPTIONS_PER_WINDOW', 2)
    llm = FakeLLM(['một', 'hai', 'ba', 'bốn'])
    app = create_app(store=SessionStore(), llm=llm, identity=lambda: 'user-1')
    with TestClient(app) as client:
        url = f'/chat/sessions/{uuid4()}/transcriptions'
        codes = [client.post(url, content=AUDIO, headers={'Content-Type': 'audio/webm'}).status_code for _ in range(3)]
    assert codes == [200, 200, 429] and len(llm.calls) == 2


def gemini(handler):
    return GeminiClient('k', 'gemini-test', transport=httpx.MockTransport(handler))


def test_gemini_client_sends_audio_inline_and_reads_the_text():
    seen = {}

    def handler(request):
        seen['body'] = json.loads(request.content)
        text = json.dumps({'text': ' Em dùng RabbitMQ. '})
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': text}]}}]})

    assert gemini(handler).transcribe(AUDIO, 'audio/webm', 'vi') == 'Em dùng RabbitMQ.'
    part = seen['body']['contents'][0]['parts'][0]['inlineData']
    assert part == {'mimeType': 'audio/webm', 'data': base64.b64encode(AUDIO).decode()}
    assert seen['body']['systemInstruction']['parts'][0]['text'] == TRANSCRIBE_RULES
    assert 'Vietnamese' in seen['body']['contents'][0]['parts'][1]['text']


@pytest.mark.parametrize('response, reason', [
    (httpx.Response(503, json={}), 'http'),
    (httpx.Response(200, json={'candidates': [{'finishReason': 'MAX_TOKENS', 'content': {'parts': []}}]}), 'incomplete'),
    (httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'no json'}]}}]}), 'invalid_json'),
])
def test_gemini_client_failures_carry_no_provider_content(response, reason):
    with pytest.raises(ProviderResponseError) as error:
        gemini(lambda request: response).transcribe(AUDIO, 'audio/webm', 'en')
    assert error.value.reason == reason and 'no json' not in str(error.value)
