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


QUESTION_TURN = {'id': 1, 'request_id': str(uuid4()), 'state': 'COMPLETED', 'question': 'Bắt đầu phỏng vấn thử',
                 'reply': {'blocks': [{'kind': 'question', 'text': 'Bạn dùng RabbitMQ thế nào?', 'citations': []}]}}


class SessionStore:
    def __init__(self, context=INTERVIEW, owner='user-1', migrated=True):
        self.context, self.owner, self.migrated, self.calls, self.voices = context, owner, migrated, [], {}

    def rpc(self, name, **kwargs):
        self.calls.append((name, kwargs.get('p_action')))
        if kwargs.get('p_user_id') != self.owner:
            raise PersistenceError(400, 'P0002')  # another user's session looks missing
        if name in ('advisor_voice_save', 'advisor_voice_list') and not self.migrated:
            raise PersistenceError(404, 'PGRST202')
        if name == 'advisor_voice_save':
            self.voices[kwargs['p_request_id']] = {'requestId': kwargs['p_request_id'], 'transcript': kwargs['p_transcript'],
                                                   'metrics': kwargs['p_metrics'], 'delivery': kwargs['p_delivery']}
            return {'saved': True}
        if name == 'advisor_voice_list':
            return {'items': list(self.voices.values())}
        return {'session': {'id': kwargs['p_args']['sessionId'], 'context': self.context}, 'turns': [QUESTION_TURN]}


class FakeLLM:
    def __init__(self, results):
        self.results, self.calls = list(results), []

    def transcribe(self, audio, mime, language, context=None):
        self.calls.append((len(audio), mime, language))
        self.context = context
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result if isinstance(result, dict) else {'text': result, 'delivery': None}


def post(llm, store=None, body=AUDIO, content_type='audio/webm;codecs=opus', user='user-1', language='vi', query=''):
    app = create_app(store=store or SessionStore(), llm=llm, identity=lambda: user)
    with TestClient(app) as client:
        return client.post(f'/chat/sessions/{uuid4()}/transcriptions?language={language}{query}', content=body,
                           headers={'Content-Type': content_type})


def test_a_recorded_answer_is_transcribed_for_the_session_owner():
    llm = FakeLLM(['Ờ, em dùng Redis để cache giỏ hàng.'])
    reply = post(llm)
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body['text'] == 'Ờ, em dùng Redis để cache giỏ hàng.' and body['language'] == 'vi'
    # Without a requestId nothing is stored; metrics still come from the transcript.
    assert body['voice']['saved'] is False and body['voice']['metrics']['fillerCount'] == 1
    assert llm.calls == [(len(AUDIO), 'audio/webm', 'vi')]
    assert llm.context['interviewQuestion'] == 'Bạn dùng RabbitMQ thế nào?' and llm.context['measuredTiming'] is None


@pytest.mark.parametrize('kwargs, status', [
    ({'content_type': 'video/webm'}, 415),
    ({'content_type': 'application/json'}, 415),
    ({'body': b'\x00' * 100}, 422),
    ({'body': b'\x00' * (2 * 1024 * 1024 + 1)}, 413),
    ({'language': 'fr'}, 422),
    ({'query': '&durationMs=5000'}, 422),                                   # timing is all or nothing
    ({'query': '&durationMs=500000&speakingMs=1&pauses=0&longestPauseMs=0'}, 422),
    ({'query': '&requestId=not-a-uuid'}, 422),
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

    assert gemini(handler).transcribe(AUDIO, 'audio/webm', 'vi', {'interviewQuestion': 'Q?'}) == {'text': 'Em dùng RabbitMQ.', 'delivery': None}
    part = seen['body']['contents'][0]['parts'][0]['inlineData']
    assert part == {'mimeType': 'audio/webm', 'data': base64.b64encode(AUDIO).decode()}
    assert seen['body']['systemInstruction']['parts'][0]['text'] == TRANSCRIBE_RULES
    context = json.loads(seen['body']['contents'][0]['parts'][1]['text'])
    assert context['feedbackLanguage'] == 'Vietnamese' and context['interviewQuestion'] == 'Q?'
    assert 'delivery' in seen['body']['generationConfig']['responseJsonSchema']['properties']


@pytest.mark.parametrize('response, reason', [
    (httpx.Response(503, json={}), 'http'),
    (httpx.Response(200, json={'candidates': [{'finishReason': 'MAX_TOKENS', 'content': {'parts': []}}]}), 'incomplete'),
    (httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'no json'}]}}]}), 'invalid_json'),
])
def test_gemini_client_failures_carry_no_provider_content(response, reason):
    with pytest.raises(ProviderResponseError) as error:
        gemini(lambda request: response).transcribe(AUDIO, 'audio/webm', 'en')
    assert error.value.reason == reason and 'no json' not in str(error.value)


DELIVERY = {'tone': {'label': 'hesitant', 'reason': 'Ngập ngừng ở đầu câu.'}, 'clarity': 4, 'fluency': 3,
            'structure': {'label': 'direct', 'note': 'Trả lời thẳng vào ý chính.'},
            'vaguePhrases': ['kiểu như', 'cái đó'], 'tips': ['Nói câu kết luận trước.', 'Bỏ "ờ" ở đầu câu.'],
            'rewrite': 'Em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.'}
SPOKEN = 'Ờ, em em dùng RabbitMQ kiểu như để xử lý đơn hàng bất đồng bộ, ờ, để API trả về nhanh.'
TIMING = '&durationMs=12000&speakingMs=9000&pauses=2&longestPauseMs=1500'


@pytest.mark.parametrize('migrated', [True, False])
def test_a_voice_answer_is_analysed_saved_and_shown_with_its_turn(migrated):
    store = SessionStore(migrated=migrated)
    llm = FakeLLM([{'text': SPOKEN, 'delivery': DELIVERY}])
    request_id = str(uuid4())
    app = create_app(store=store, llm=llm, identity=lambda: 'user-1')
    with TestClient(app) as client:
        sid = uuid4()
        body = client.post(f'/chat/sessions/{sid}/transcriptions?language=vi&requestId={request_id}{TIMING}', content=AUDIO,
                           headers={'Content-Type': 'audio/webm'}).json()
        QUESTION_TURN_ANSWER = {**QUESTION_TURN, 'id': 2, 'request_id': request_id, 'question': SPOKEN}
        store_turns = [QUESTION_TURN, QUESTION_TURN_ANSWER]
        store.rpc = (lambda original: lambda name, **kw: ({'session': {'id': str(sid), 'context': INTERVIEW}, 'turns': [dict(t) for t in store_turns]}
                                                       if kw.get('p_action') == 'read' else original(name, **kw)))(store.rpc)
        page = client.get(f'/chat/sessions/{sid}').json()
    voice = body['voice']
    assert voice['saved'] is migrated and voice['requestId'] == request_id
    metrics = voice['metrics']
    assert metrics['fillers'] == {'ờ': 2, 'kiểu như': 1} and metrics['fillerCount'] == 3 and metrics['repeatCount'] == 1
    assert metrics['durationSeconds'] == 12.0 and metrics['pauseCount'] == 2 and metrics['longestPauseSeconds'] == 1.5
    assert metrics['wordsPerMinute'] == round(metrics['wordCount'] * 60000 / 9000)
    # Only phrases that were actually said are kept.
    assert voice['delivery']['vaguePhrases'] == ['kiểu như'] and voice['delivery']['fluency'] == 3
    assert llm.context['measuredTiming'] == {'durationMs': 12000, 'speakingMs': 9000, 'pauses': 2, 'longestPauseMs': 1500}
    answer = page['turns'][1]
    if migrated:
        assert answer['voice'] == {'transcript': SPOKEN, 'metrics': metrics, 'delivery': voice['delivery']}
    else:
        assert 'voice' not in answer  # before the migration the page still loads
    assert 'voice' not in page['turns'][0]


def test_delivery_that_invents_numbers_or_breaks_the_schema_is_dropped():
    from app.voice import check_delivery
    assert check_delivery({**DELIVERY, 'rewrite': 'Em giảm 40% thời gian phản hồi bằng RabbitMQ.'}, SPOKEN)['rewrite'] is None
    assert check_delivery({**DELIVERY, 'rewrite': 'Em dùng 2 queue.'}, 'Em dùng 2 queue, ờ.')['rewrite'] == 'Em dùng 2 queue.'
    assert check_delivery({**DELIVERY, 'clarity': 7}, SPOKEN) is None
    assert check_delivery({**DELIVERY, 'tone': {'label': 'angry', 'reason': 'x'}}, SPOKEN) is None
    assert check_delivery({**DELIVERY, 'extra': 1}, SPOKEN) is None
    assert check_delivery({**DELIVERY, 'tips': ['  ']}, SPOKEN) is None
    assert check_delivery(None, SPOKEN) is None
    # A broken analysis never fails the transcription itself.
    reply = post(FakeLLM([{'text': SPOKEN, 'delivery': {'tone': 'bad'}}]))
    assert reply.status_code == 200 and reply.json()['voice']['delivery'] is None


def test_metrics_count_fillers_on_whole_words_only():
    from app.voice import BrowserMetrics, answer_metrics
    vi = answer_metrics('Thì là em dùng Redis, à, kiểu dữ liệu hash; ờm ờm.', 'vi', None)
    assert vi['fillers'] == {'ờm': 2, 'à': 1, 'thì là': 1} and vi['repeatCount'] == 0  # "kiểu dữ liệu" is not a filler
    en = answer_metrics('Um, I use Kafka, you know, like a log. Umbrella.', 'en',
                        BrowserMetrics(durationMs=10000, speakingMs=1000, pauses=0, longestPauseMs=0))
    assert en['fillers'] == {'um': 1, 'you know': 1}
    assert en['wordsPerMinute'] == round(en['wordCount'] * 6)  # speaking time < 3 s falls back to duration
    assert 'wordsPerMinute' not in answer_metrics('Ngắn.', 'vi', BrowserMetrics(durationMs=2000, speakingMs=2000, pauses=0, longestPauseMs=0))


def test_speed_is_judged_only_from_the_measured_pace():
    from app.voice import BrowserMetrics, answer_metrics, check_delivery
    timing = lambda speaking: BrowserMetrics(durationMs=speaking + 1000, speakingMs=speaking, pauses=0, longestPauseMs=0)
    text = 'Em dùng Redis để cache giỏ hàng và đặt thời gian hết hạn cho từng key.'  # 16 words
    fast = answer_metrics(text, 'vi', timing(4000))
    assert fast['wordsPerMinute'] == 240 and fast['pace'] == {'label': 'too_fast', 'low': 120, 'high': 170}
    assert answer_metrics(text, 'vi', timing(6000))['pace']['label'] == 'good'
    assert answer_metrics(text, 'vi', timing(10000))['pace']['label'] == 'slow'
    assert 'pace' not in answer_metrics(text, 'vi', None)
    model = {**DELIVERY, 'tone': {'label': 'rushed', 'reason': 'Giọng đều, tốc độ hơi chậm.'},
             'tips': ['Giảm tốc độ nói.', 'Nói chậm lại một chút.', 'Bỏ "ờ" ở đầu câu.']}
    # Too fast: the measured tip comes first with the number; the model's own speed tips are dropped.
    value = check_delivery(model, text, fast, 'vi')
    assert value['tips'] == ['Bạn nói 240 từ/phút, nhanh hơn mức dễ nghe 120–170 từ/phút; hãy chậm lại và ngắt nhẹ sau mỗi ý chính.',
                             'Bỏ "ờ" ở đầu câu.']
    assert value['tone'] == {'label': 'rushed', 'reason': 'Giọng đều.'}  # rushed agrees with the measurement
    # Good pace: no speed tip, and "rushed" without a fast measurement is not kept.
    good = check_delivery(model, text, answer_metrics(text, 'vi', timing(6000)), 'vi')
    assert good['tips'] == ['Bỏ "ờ" ở đầu câu.'] and good['tone']['label'] == 'calm'
    only_speed = check_delivery({**model, 'tone': {'label': 'hesitant', 'reason': 'Tốc độ nói chậm.'}}, text, None, 'en')
    assert only_speed['tone']['reason'] == 'Hesitations and fillers between ideas.'
