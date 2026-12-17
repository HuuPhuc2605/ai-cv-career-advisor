"""Interview questions read aloud with Gemini TTS: only the owner's own question turn, cached, audio never stored."""
import base64
import json
import struct
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main as advisor_main
from app.main import create_app, spoken_question
from app.pipeline import DEFAULT_TTS_MODEL, GeminiClient, ProviderResponseError
from app.pronunciation import speech_part
from cvision_runtime.backend import PersistenceError

INTERVIEW = {'kind': 'agent', 'interview': {'questionCount': 3}, 'sources': {'cvRevisionIds': ['rev_a']}}
WAV = b'RIFF' + struct.pack('<I', 40) + b'WAVE' + b'\x00' * 36
ASKED = str(uuid4())
TURNS = [{'id': 1, 'request_id': ASKED, 'state': 'COMPLETED', 'language': 'vi', 'question': 'Bắt đầu phỏng vấn thử',
          'reply': {'interview': {'questionNumber': 2, 'total': 3},
                    'blocks': [{'kind': 'advice', 'text': 'Câu trả lời tốt.', 'citations': []},
                               {'kind': 'question', 'text': 'Bạn **dùng** [[Redis]] thế nào?', 'citations': ['cv:1']}]}}]


class Store:
    def __init__(self, context=INTERVIEW, turns=TURNS):
        self.context, self.turns, self.calls = context, turns, []

    def rpc(self, name, **kwargs):
        self.calls.append(name)
        if kwargs.get('p_user_id') != 'user-1':
            raise PersistenceError(400, 'P0002')
        return {'session': {'id': kwargs['p_args']['sessionId'], 'context': self.context}, 'turns': self.turns}


class FakeLLM:
    def __init__(self, results=None):
        self.results, self.spoken = list(results or [WAV] * 50), []

    def speak(self, text, language):
        self.spoken.append((text, language))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def client(llm, store=None, user='user-1'):
    return TestClient(create_app(store=store or Store(), llm=llm, identity=lambda: user))


def test_the_owner_hears_the_question_of_a_turn_and_a_replay_is_cached():
    llm = FakeLLM()
    session = str(uuid4())
    with client(llm) as api:
        first = api.post(f'/chat/sessions/{session}/speech', json={'requestId': ASKED})
        again = api.post(f'/chat/sessions/{session}/speech', json={'requestId': ASKED})
    assert first.status_code == 200, first.text
    assert first.json() == {'mime': 'audio/wav', 'audio': base64.b64encode(WAV).decode()} == again.json()
    # Only the question block is read, numbered, without markdown or citation markers; Gemini is called once.
    assert llm.spoken == [('Câu hỏi 2. Bạn dùng Redis thế nào?', 'vi')]


@pytest.mark.parametrize('store, user, body, status', [
    (Store(), 'user-2', {'requestId': ASKED}, 404),                       # another user's session looks missing
    (Store(context={'kind': 'agent'}), 'user-1', {'requestId': ASKED}, 409),  # not an interview
    (Store(), 'user-1', {'requestId': str(uuid4())}, 404),                # unknown turn
    (Store(turns=[{**TURNS[0], 'state': 'RUNNING'}]), 'user-1', {'requestId': ASKED}, 404),
    (Store(turns=[{**TURNS[0], 'reply': {'blocks': [{'kind': 'advice', 'text': 'Tổng kết', 'citations': []}]}}]),
     'user-1', {'requestId': ASKED}, 404),                                # the final summary asks nothing
    (Store(), 'user-1', {'requestId': 'nope'}, 422),
    (Store(), 'user-1', {'requestId': ASKED, 'text': 'đọc câu bất kỳ'}, 422),  # free text is never spoken
])
def test_only_an_owned_completed_question_turn_is_spoken(store, user, body, status):
    llm = FakeLLM()
    with client(llm, store, user) as api:
        assert api.post(f'/chat/sessions/{uuid4()}/speech', json=body).status_code == status
    assert llm.spoken == []


def test_provider_errors_become_503_after_one_retry(monkeypatch):
    monkeypatch.setattr(advisor_main, 'OVERLOAD_BACKOFF_SECONDS', (0, 0))
    llm = FakeLLM([ProviderResponseError('http', 503), WAV])
    with client(llm) as api:
        assert api.post(f'/chat/sessions/{uuid4()}/speech', json={'requestId': ASKED}).status_code == 200
    llm = FakeLLM([ProviderResponseError('http', 503), ProviderResponseError('http', 503)])
    with client(llm) as api:
        reply = api.post(f'/chat/sessions/{uuid4()}/speech', json={'requestId': ASKED})
    assert reply.status_code == 503 and len(llm.spoken) == 2
    llm = FakeLLM([ProviderResponseError('http', 429)])
    with client(llm) as api:
        assert api.post(f'/chat/sessions/{uuid4()}/speech', json={'requestId': ASKED}).status_code == 503
    assert len(llm.spoken) == 1


def test_new_speech_is_rate_limited_per_user(monkeypatch):
    monkeypatch.setattr(advisor_main, 'SPEECHES_PER_WINDOW', 2)
    llm = FakeLLM()
    with client(llm) as api:
        codes = [api.post(f'/chat/sessions/{uuid4()}/speech', json={'requestId': ASKED}).status_code for _ in range(3)]
    assert codes == [200, 200, 429] and len(llm.spoken) == 2


def test_spoken_question_uses_the_turn_language():
    assert spoken_question({**TURNS[0], 'language': 'en'}).startswith('Question 2. ')
    assert spoken_question({'reply': {'blocks': [{'kind': 'question', 'text': '  Why   Kafka? '}]}}) == 'Why Kafka?'
    assert spoken_question({'reply': None}) is None


def test_technical_symbols_survive_markdown_and_terms_match_whole_words():
    question = '## Bạn dùng **C#**, C++ và .NET với OpenAPI hay FastAPI?'
    turn = {'reply': {'blocks': [{'kind': 'question', 'text': question}]}}
    text = spoken_question(turn)
    assert speech_part(text, 'vi', DEFAULT_TTS_MODEL)['text'] == (
        'Bạn dùng C sharp, C plus plus và dot net với OpenAPI hay FastAPI?')
    assert turn['reply']['blocks'][0]['text'] == question


def gemini(handler):
    return GeminiClient('key', 'flash', transport=httpx.MockTransport(handler))


def test_gemini_speak_returns_wav_from_wav_or_raw_pcm():
    seen = []

    def reply(mime, data):
        def handler(request):
            seen.append((request.url.path, json.loads(request.content)))
            return httpx.Response(200, json={'candidates': [{'content': {'parts': [
                {'inlineData': {'mimeType': mime, 'data': base64.b64encode(data).decode()}}]}}]})
        return handler

    assert gemini(reply('audio/wav', WAV)).speak('Bạn dùng JWT trong REST API với Node.js thế nào?') == WAV
    path, body = seen[-1]
    part = body['contents'][0]['parts'][0]
    assert part['text'] == 'Bạn dùng J W T trong rest A P I với Node J S thế nào?'
    assert 'Vietnamese' in part['speechMetadata']['style'] and 'English' in part['speechMetadata']['style']
    gemini(reply('audio/wav', WAV)).speak('Why MySQL over PostgreSQL?', language='en')
    english = seen[-1][1]['contents'][0]['parts'][0]
    assert english['text'] == 'Why My S Q L over Postgres Q L?'
    assert 'Vietnamese' not in english['speechMetadata']['style']
    assert path.endswith(f'models/{DEFAULT_TTS_MODEL}:generateContent')
    assert body['generationConfig']['responseModalities'] == ['AUDIO']
    assert body['generationConfig']['speechConfig']['voiceConfig']['prebuiltVoiceConfig']['voiceName'] == 'Kore'
    pcm = b'\x01\x00' * 100
    wav = gemini(reply('audio/L16;codec=pcm;rate=16000', pcm)).speak('Xin chào')
    assert wav[:4] == b'RIFF' and wav[8:12] == b'WAVE' and wav.endswith(pcm)
    assert struct.unpack('<I', wav[24:28])[0] == 16000
    with pytest.raises(ProviderResponseError):
        gemini(reply('audio/mpeg', b'ID3')).speak('Xin chào')
    with pytest.raises(ProviderResponseError) as error:
        gemini(lambda request: httpx.Response(429)).speak('Xin chào')
    assert error.value.status == 429


def test_tts_model_and_voice_names_are_validated():
    with pytest.raises(ValueError):
        GeminiClient('key', 'flash', tts_model='bad/model')
    client_ = GeminiClient('key', 'flash', tts_model='gemini-x-tts', tts_voice='Puck')
    assert (client_.tts_model, client_.tts_voice) == ('gemini-x-tts', 'Puck')
