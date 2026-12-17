"""Authenticated REST chat with durable claims and fail-closed source validation."""
import asyncio
import base64
import logging
import re
import os
import time
import httpx
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from cvision_runtime.backend import Backend, PersistenceError, api_failure, current_user
from app.interview import INTERVIEW_RULES, check_interview_reply, interview_plan, previous_scores
from app.pipeline import (AGENT_MAX_OUTPUT_TOKENS, AGENT_RULES, InterviewAdvice, OVERLOAD_BACKOFF_SECONDS, RETRYABLE_REPLY_REASONS, GeminiClient,
                          ProviderResponseError, build_context, validate_reply)
from app.agent import final_payload, gather_sources, prune_citations, public_steps
from app.agent_tools import AgentTools
from app.correlation import correlation_middleware
from app.voice import BrowserMetrics, answer_metrics, check_delivery


# Recorded interview answers: MediaRecorder formats from Chromium/Firefox (webm/ogg opus) and Safari (mp4).
AUDIO_TYPES = {'audio/webm', 'audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav', 'audio/x-wav'}
MAX_AUDIO_BYTES = 2 * 1024 * 1024
MIN_AUDIO_BYTES = 1024
TRANSCRIPTIONS_PER_WINDOW, TRANSCRIPTION_WINDOW_SECONDS = 12, 300
# Questions read aloud: new audio at most 20 times per 10 minutes per user; replays come from a small cache.
SPEECHES_PER_WINDOW, SPEECH_WINDOW_SECONDS, SPEECH_CACHE_SIZE = 20, 600, 32
MAX_SPOKEN_CHARS = 1200


class SpeechInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    requestId: UUID


def spoken_question(turn: dict) -> str | None:
    """The interviewer's question of one turn as plain text to read aloud, or None if the turn asks nothing."""
    reply = turn.get('reply') or {}
    blocks = [b.get('text') for b in reply.get('blocks') or [] if isinstance(b, dict) and b.get('kind') == 'question']
    text = next((t for t in reversed(blocks) if isinstance(t, str) and t.strip()), None)
    if not text:
        return None
    text = re.sub(r'\s+', ' ', re.sub(r'\[\[|\]\]|[*_`>]|(?<![Cc])#', '', text)).strip()[:MAX_SPOKEN_CHARS]
    number = (reply.get('interview') or {}).get('questionNumber')
    if isinstance(number, int) and not isinstance(number, bool):
        text = f"{'Question' if turn.get('language') == 'en' else 'Câu hỏi'} {number}. {text}"
    return text


SourceId = Annotated[str, Field(min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')]


class AgentSources(BaseModel):
    """Sources the user allows the agent to read; tools refuse anything else."""
    model_config = ConfigDict(extra='forbid')
    cvRevisionIds: list[SourceId] = Field(default_factory=list, max_length=3)
    taskIds: list[SourceId] = Field(default_factory=list, max_length=3)
    githubJobIds: list[UUID] = Field(default_factory=list, max_length=2)


class InterviewSettings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    questionCount: int = Field(ge=3, le=10)


class Context(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['general', 'cv', 'matching', 'github', 'agent'] = 'general'
    githubJobId: UUID | None = None
    cvRevisionId: str | None = Field(None, min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')
    taskId: str | None = Field(None, min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')
    sources: AgentSources | None = None
    interview: InterviewSettings | None = None

    @model_validator(mode='after')
    def valid_binding(self):
        if self.kind == 'agent':
            s = self.sources
            if (self.githubJobId or self.cvRevisionId or self.taskId or s is None
                    or not (s.cvRevisionIds or s.taskIds or s.githubJobIds)):
                raise ValueError('Invalid agent binding')
            if self.interview is not None and not s.cvRevisionIds:
                raise ValueError('A mock interview needs a confirmed CV')
            return self
        if self.sources is not None or self.interview is not None:
            raise ValueError('Invalid context binding')
        if self.kind == 'github':
            if not self.githubJobId or self.cvRevisionId or self.taskId:
                raise ValueError('Invalid GitHub binding')
            return self
        if self.githubJobId:
            raise ValueError('Invalid context binding')
        if (self.kind == 'general' and (self.cvRevisionId or self.taskId)
            or self.kind == 'cv' and (not self.cvRevisionId or self.taskId)
            or self.kind == 'matching' and (not self.taskId or self.cvRevisionId)):
            raise ValueError('Invalid context binding')
        return self


class SessionInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: UUID
    title: str = Field(min_length=1, max_length=120)
    context: Context = Field(default_factory=Context)


class TurnInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    requestId: UUID
    question: str = Field(min_length=1, max_length=4000)
    language: Literal['vi', 'en'] = 'vi'


def create_app(store=None, llm=None, identity=current_user):
    @asynccontextmanager
    async def lifespan(app):
        load_dotenv(override=False)
        os.environ.setdefault('JWT_CLOCK_SKEW_SECONDS', '30')
        app.state.store = store or Backend(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SECRET_KEY'])
        # GitHub jobs are separate from the 18s chat deadline. Their RPCs may
        # include cold owner-read contracts and must not inherit chat's 3s limit.
        app.state.github_store = store or Backend(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SECRET_KEY'])
        if not store:
            app.state.github_store.http.timeout = httpx.Timeout(5)
        app.state.llm = llm or GeminiClient(os.environ['GEMINI_API_KEY'], os.environ['ADVISOR_MODEL'],
                                            audio_model=os.environ.get('ADVISOR_AUDIO_MODEL') or None,
                                            tts_model=os.environ.get('ADVISOR_TTS_MODEL') or None,
                                            tts_voice=os.environ.get('ADVISOR_TTS_VOICE') or None)
        # Bound persistence independently; outer deadline does not extend a DB transaction.
        if not store:
            app.state.store.http.timeout = httpx.Timeout(3)
        try:
            yield
        finally:
            if not store:
                app.state.github_store.http.close()
            for resource in (app.state.store, app.state.llm):
                if hasattr(resource, 'http'):
                    resource.http.close()

    app = FastAPI(title='CVision AI Advisor', lifespan=lifespan)
    app.middleware('http')(correlation_middleware)
    logger = logging.getLogger('advisor.http')

    @app.middleware('http')
    async def request_timing(request, call_next):
        started = time.perf_counter()
        started_ms = int(time.time() * 1000)
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get('route')
            path = route.path if route else 'unmatched'
            workflow_id = getattr(request.state, 'workflow_id', '')
            if not workflow_id:
                workflow_id = request.scope.get('path_params', {}).get('job_id', '')
            end_ms = int(time.time() * 1000)
            logger.info('request_timing route=%s method=%s status=%s workflow_id=%s start_ms=%s end_ms=%s duration_ms=%.2f',
                        path, request.method, status, workflow_id, started_ms, end_ms, (time.perf_counter()-started)*1000)
    from cvision_runtime.admin import attach_stats
    attach_stats(app, identity, 'advisor', lambda: app.state.store)
    from app.github_api import attach_github
    verify_github_chat = attach_github(app, identity)

    async def op(user, action, **args):
        try:
            return await asyncio.to_thread(app.state.store.rpc, 'advisor_operation',
                p_user_id=user, p_action=action, p_args=args)
        except PersistenceError as error:
            api_failure(error)

    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': 'advisor-chatbot'}

    @app.get('/ready')
    async def ready():
        return await op('', 'health')

    @app.post('/chat/sessions', status_code=201)
    async def create(body: SessionInput, user: str = Depends(identity)):
        return await op(user, 'create', **body.model_dump(mode='json', exclude_none=True))

    @app.get('/chat/contexts')
    async def contexts(kind: Literal['cv', 'matching'], user: str = Depends(identity),
                       before: str | None = Query(None, max_length=200),
                       cursor_time: str | None = Query(None, alias='cursorTime', max_length=100)):
        try:
            if kind == 'cv':
                return await asyncio.to_thread(app.state.store.rpc, 'parser_advisor_revisions',
                                               p_user_id=user, p_before=before)
            args = {'limit': 20, 'status': 'COMPLETED'}
            if before and cursor_time:
                args.update(cursorId=before, cursorTime=cursor_time)
            return await asyncio.to_thread(app.state.store.rpc, 'matcher_history', p_user_id=user, p_args=args)
        except PersistenceError as error:
            api_failure(error)

    @app.get('/chat/sessions')
    async def sessions(user: str = Depends(identity), limit: int = Query(20, ge=1, le=50), before: UUID | None = None,
                       mode: Literal['chat', 'interview'] | None = None):
        if mode is None:
            return await op(user, 'list', limit=limit, **({'before': str(before)} if before else {}))
        try:
            return await asyncio.to_thread(app.state.store.rpc, 'advisor_list_sessions', p_user_id=user, p_mode=mode,
                                           p_before=str(before) if before else None, p_limit=limit)
        except PersistenceError as error:
            if error.status != 404 and error.code != 'PGRST202':
                api_failure(error)
        # Migration 202612110001 not applied yet: filter one unfiltered page (may return fewer items).
        page = await op(user, 'list', limit=limit, **({'before': str(before)} if before else {}))
        return {'items': [s for s in page.get('items') or []
                          if ('interview' in (s.get('context') or {})) == (mode == 'interview')]}

    @app.get('/chat/sessions/{session_id}')
    async def read(session_id: UUID, user: str = Depends(identity),
                   limit: int = Query(20, ge=1, le=50), before: int | None = Query(None, ge=1)):
        page = await op(user, 'read', sessionId=str(session_id), limit=limit,
                        **({'before': str(before)} if before else {}))
        if 'interview' in ((page.get('session') or {}).get('context') or {}) and page.get('turns'):
            # Voice answers (transcript, metrics, delivery) join their answer turn by requestId.
            try:
                voices = await asyncio.to_thread(app.state.store.rpc, 'advisor_voice_list',
                                                 p_user_id=user, p_session_id=str(session_id))
                by_request = {v['requestId']: v for v in voices.get('items') or [] if isinstance(v, dict)}
                for turn in page['turns']:
                    voice = by_request.get(turn.get('request_id'))
                    if voice:
                        turn['voice'] = {k: voice.get(k) for k in ('transcript', 'metrics', 'delivery')}
            except PersistenceError as error:
                # Before the voice migration (or on a transient failure) turns are shown without voice analysis.
                logger.warning('voice_list_unavailable status=%s code=%s', error.status, error.code)
        return page

    @app.delete('/chat/sessions/{session_id}')
    async def delete(session_id: UUID, user: str = Depends(identity)):
        return await op(user, 'delete', sessionId=str(session_id))

    transcription_calls: dict[str, deque] = {}

    def allow_transcription(user: str) -> bool:
        now = time.monotonic()
        calls = transcription_calls.setdefault(user, deque())
        while calls and now - calls[0] > TRANSCRIPTION_WINDOW_SECONDS:
            calls.popleft()
        if len(calls) >= TRANSCRIPTIONS_PER_WINDOW:
            return False
        calls.append(now)
        return True

    @app.post('/chat/sessions/{session_id}/transcriptions')
    async def transcription(session_id: UUID, request: Request, user: str = Depends(identity),
                            language: Literal['vi', 'en'] = 'vi', request_id: UUID | None = Query(None, alias='requestId'),
                            duration_ms: int | None = Query(None, alias='durationMs'), speaking_ms: int | None = Query(None, alias='speakingMs'),
                            pauses: int | None = Query(None), longest_pause_ms: int | None = Query(None, alias='longestPauseMs')):
        """Speech to text plus delivery analysis for one recorded interview answer.

        Audio stays in memory: never stored or logged. With requestId (the answer turn about to be sent),
        the transcript, metrics and delivery are saved for that turn; the audio itself never is.
        """
        timing = (duration_ms, speaking_ms, pauses, longest_pause_ms)
        browser = None
        if any(v is not None for v in timing):
            try:
                browser = BrowserMetrics(durationMs=duration_ms, speakingMs=speaking_ms, pauses=pauses, longestPauseMs=longest_pause_ms)
            except ValueError:
                raise HTTPException(422, 'Chỉ số ghi âm không hợp lệ.') from None
        mime = request.headers.get('content-type', '').split(';')[0].strip().lower()
        if mime not in AUDIO_TYPES:
            raise HTTPException(415, 'Định dạng ghi âm chưa được hỗ trợ.')
        declared = request.headers.get('content-length', '')
        if declared.isdigit() and int(declared) > MAX_AUDIO_BYTES:
            raise HTTPException(413, 'Bản ghi âm vượt quá 2 MB (tối đa khoảng 2 phút).')
        audio = bytearray()
        async for chunk in request.stream():
            audio.extend(chunk)
            if len(audio) > MAX_AUDIO_BYTES:
                raise HTTPException(413, 'Bản ghi âm vượt quá 2 MB (tối đa khoảng 2 phút).')
        if len(audio) < MIN_AUDIO_BYTES:
            raise HTTPException(422, 'Bản ghi âm quá ngắn.')
        page = await op(user, 'read', sessionId=str(session_id), limit=1)
        last = (page.get('turns') or [None])[-1] or {}
        asked = [b.get('text') for b in ((last.get('reply') or {}).get('blocks') or []) if isinstance(b, dict) and b.get('kind') == 'question']
        if 'interview' not in ((page.get('session') or {}).get('context') or {}):
            raise HTTPException(409, 'Chỉ buổi phỏng vấn mới nhận câu trả lời bằng giọng nói.')
        if not allow_transcription(user):
            raise HTTPException(429, 'Bạn đã chép lời quá nhiều lần trong 5 phút. Hãy thử lại sau ít phút.')
        overloads = list(OVERLOAD_BACKOFF_SECONDS)
        started = time.monotonic()
        while True:
            try:
                context = {'interviewQuestion': asked[-1][:1000] if asked and isinstance(asked[-1], str) else None,
                           'measuredTiming': browser.model_dump() if browser else None}
                result = await asyncio.to_thread(app.state.llm.transcribe, bytes(audio), mime, language, context)
                break
            except ProviderResponseError as error:
                # Retry an overload only early on, so one request stays well inside the 60 s client timeout.
                if error.status in (500, 502, 503, 504) and overloads and time.monotonic() - started + overloads[0] < 15:
                    logger.warning('transcription_provider_retry status=%s', error.status)
                    await asyncio.sleep(overloads.pop(0))
                    continue
                logger.warning('transcription_failed reason=%s status=%s bytes=%s', error.reason, error.status, len(audio))
                if error.status == 429:
                    raise HTTPException(503, 'Dịch vụ chép lời đang hết hạn mức Gemini. Hãy thử lại sau hoặc gõ câu trả lời.') from None
                if error.status in (500, 502, 503, 504):
                    raise HTTPException(503, 'Gemini đang quá tải nên chưa chép lời được. Hãy thử lại sau ít phút hoặc gõ câu trả lời.') from None
                raise HTTPException(503, 'Chưa chép lời được bản ghi âm. Hãy thử lại hoặc gõ câu trả lời.') from None
        text = result['text'][:4000]
        if not text:
            raise HTTPException(422, 'Không nghe rõ lời nói trong bản ghi. Hãy nói gần micro hơn rồi ghi lại.')
        metrics = answer_metrics(text, language, browser)
        delivery = check_delivery(result.get('delivery'), text, metrics, language)
        if result.get('delivery') is not None and delivery is None:
            logger.warning('voice_delivery_rejected')
        saved = False
        if request_id is not None:
            try:
                await asyncio.to_thread(app.state.store.rpc, 'advisor_voice_save', p_user_id=user, p_session_id=str(session_id),
                                        p_request_id=str(request_id), p_transcript=text, p_metrics=metrics, p_delivery=delivery)
                saved = True
            except PersistenceError as error:
                # The transcript still reaches the user; only the stored analysis is missing (e.g. migration not applied).
                logger.warning('voice_save_failed status=%s code=%s', error.status, error.code)
        return {'text': text, 'language': language,
                'voice': {'requestId': str(request_id) if request_id else None, 'metrics': metrics, 'delivery': delivery, 'saved': saved}}

    speech_calls: dict[str, deque] = {}
    speech_cache: OrderedDict[tuple[str, str, str], bytes] = OrderedDict()

    @app.post('/chat/sessions/{session_id}/speech')
    async def speech(session_id: UUID, body: SpeechInput, user: str = Depends(identity)):
        """Read one interview question aloud (Gemini TTS). Only the owner's own question turn is spoken."""
        page = await op(user, 'read', sessionId=str(session_id), limit=20)
        if 'interview' not in ((page.get('session') or {}).get('context') or {}):
            raise HTTPException(409, 'Chỉ buổi phỏng vấn mới có câu hỏi đọc thành tiếng.')
        turn = next((t for t in page.get('turns') or [] if isinstance(t, dict) and t.get('request_id') == str(body.requestId)), None)
        text = spoken_question(turn) if turn and turn.get('state') == 'COMPLETED' else None
        if not text:
            raise HTTPException(404, 'Lượt này không có câu hỏi để đọc.')
        key = (user, str(session_id), str(body.requestId))
        audio = speech_cache.get(key)
        if audio is None:
            now = time.monotonic()
            calls = speech_calls.setdefault(user, deque())
            while calls and now - calls[0] > SPEECH_WINDOW_SECONDS:
                calls.popleft()
            if len(calls) >= SPEECHES_PER_WINDOW:
                raise HTTPException(429, 'Đã đọc quá nhiều câu hỏi trong 10 phút; câu hỏi vẫn hiện bằng chữ.')
            calls.append(now)
            overloads = list(OVERLOAD_BACKOFF_SECONDS[:1])
            while True:
                try:
                    audio = await asyncio.to_thread(app.state.llm.speak, text, language=turn.get('language', 'vi'))
                    break
                except ProviderResponseError as error:
                    if error.status in (500, 502, 503, 504) and overloads:
                        await asyncio.sleep(overloads.pop(0))
                        continue
                    logger.warning('speech_failed reason=%s status=%s', error.reason, error.status)
                    raise HTTPException(503, 'Chưa đọc được câu hỏi bằng giọng Gemini.') from None
            speech_cache[key] = audio
            while len(speech_cache) > SPEECH_CACHE_SIZE:
                speech_cache.popitem(last=False)
        speech_cache.move_to_end(key)
        return {'mime': 'audio/wav', 'audio': base64.b64encode(audio).decode('ascii')}

    @app.post('/chat/sessions/{session_id}/messages')
    async def message(session_id: UUID, body: TurnInput, user: str = Depends(identity)):
        turn_started = time.monotonic()
        args = dict(sessionId=str(session_id), requestId=str(body.requestId), token=str(uuid4()))
        claim = await op(user, 'claim', **args, question=body.question, language=body.language)
        if claim['cached']:
            return claim['turn']
        stage = 'context'
        try:
            # Agent turns read sources with tools first; the 40 s SQL lease still bounds them.
            async with asyncio.timeout(35) as scope:
                raw = await op(user, 'context', sessionId=str(session_id))
                agent_mode = raw['binding']['kind'] == 'agent'
                if not agent_mode:  # classic chat keeps its 18 s deadline
                    scope.reschedule(asyncio.get_running_loop().time() + 18 - (time.monotonic() - turn_started))
                await asyncio.to_thread(verify_github_chat, user, raw)
                # Permission check may race disconnect; recheck SQL generation before send.
                if raw['binding']['kind'] == 'github':
                    raw = await op(user, 'context', sessionId=str(session_id))
                stage = 'build_context'
                context = ({'sources': {}, 'truncated': False, 'binding': raw['binding'], 'superseded': False}
                           if agent_mode else build_context(raw, body.question))
                stage = 'history'
                history = await op(user, 'read', sessionId=str(session_id), limit=12)
                plan = interview_plan(raw['binding'], history['turns']) if agent_mode else None
                if plan and plan['step'] == 'finished':
                    plan = None  # after the summary the session continues as a normal agent chat
                sources = context['sources']
                # Include bounded self-reports; never present them as verified CV facts.
                sources[f'user:{body.requestId}'] = {'kind': 'self', 'text': body.question}
                recent = []
                history_size = 0
                for turn in reversed(history['turns']):
                    if turn['state'] == 'COMPLETED':
                        entry = {'question': turn['question'], 'reply': (turn['reply'] or {}).get('blocks', [])}
                        cost = len(str(entry))
                        # An interview keeps every earlier question/answer (at most 11 turns).
                        if history_size + cost <= (16000 if plan else 12000) and len(recent) < (11 if plan else 6):
                            sources[f"user:{turn['request_id']}"] = {'kind': 'self', 'text': turn['question']}
                            recent.append(entry)
                            history_size += cost
                payload = {'language': 'auto', 'fallbackLanguage': body.language, 'question': body.question,
                           'context': context, 'recent': list(reversed(recent))}
                generate = app.state.llm.generate
                if agent_mode:
                    stage = 'agent_tools'
                    tools = AgentTools(app.state.store, app.state.github_store, user, raw['binding'])
                    task = {'interview': plan} if plan else None
                    await gather_sources(app.state.llm, tools, raw['binding'], body.question,
                                         list(reversed(recent)), body.language, turn_started + 35, task)
                    sources.update(tools.sources)
                    payload = final_payload(tools, body.question, list(reversed(recent)), body.language, raw['binding'])
                    # The candidate's own messages are citable as self reports (e.g. an interview answer).
                    payload['context'] = {**payload['context'], 'sources': {
                        **tools.sources, **{k: v for k, v in sources.items() if k.startswith('user:')}}}
                    if plan:
                        payload['interview'] = {**plan, 'previousScores': previous_scores(history['turns'])}
                        generate = lambda value: app.state.llm.generate(value, rules=INTERVIEW_RULES,
                                                                        max_tokens=AGENT_MAX_OUTPUT_TOKENS,
                                                                        schema=InterviewAdvice)
                    else:
                        generate = lambda value: app.state.llm.generate(value, rules=AGENT_RULES,
                                                                        max_tokens=AGENT_MAX_OUTPUT_TOKENS)
                started = time.perf_counter()
                stage = 'generate'
                try:
                    overloads = list(OVERLOAD_BACKOFF_SECONDS)
                    attempt = 0
                    while attempt < 2:
                        stage = 'generate'
                        try:
                            value = await asyncio.to_thread(generate, payload)
                        except ProviderResponseError as provider_error:
                            remaining = (35 if agent_mode else 18) - (time.monotonic() - turn_started)
                            # Provider overload (5xx) is retried with backoff while the turn has
                            # time; quota/model failures are never looped.
                            if provider_error.status in (500, 502, 503, 504) and overloads and remaining - overloads[0] > 6:
                                logger.warning('chat_provider_retry status=%s', provider_error.status)
                                await asyncio.sleep(overloads.pop(0))
                                continue
                            # A cut-off or malformed answer gets one shorter retry when time remains.
                            if attempt == 0 and provider_error.reason in RETRYABLE_REPLY_REASONS and remaining > 8:
                                logger.warning('chat_reply_retry reason=%s', provider_error.reason)
                                payload = {**payload, 'validationFeedback': (
                                    'The previous response was cut off or not valid JSON. Answer again much more '
                                    'briefly: at most 4 short blocks with the most important points only.')}
                                attempt += 1
                                continue
                            raise
                        stage = 'validate_reply'
                        try:
                            # The interview score is checked separately; Advice itself forbids extra keys.
                            if agent_mode:
                                value = prune_citations(value, sources)
                            reply = validate_reply({'blocks': value.get('blocks')} if plan and isinstance(value, dict) else value, sources)
                            interview_state = check_interview_reply(value, reply, plan) if plan else None
                            break
                        except ValueError as rejected:
                            if attempt:
                                raise
                            attempt += 1
                            logger.warning('chat_reply_rejected retry=1 reason=%s', str(rejected)[:60])
                            payload = {**payload, 'validationFeedback': (
                                'The previous response failed validation. Produce a new concise answer. '
                                'Use only source keys provided. For factual blocks, every numeric token '
                                'must occur verbatim in its cited sources: do not count or infer numbers, '
                                'convert dates, or add numbered list prefixes. Omit unsupported claims. '
                                'Use advice/question for general guidance, never to disguise factual claims.'
                                + (' Interview: give an integer score 1-5 when evaluating, end with exactly one '
                                   'question block when asking, and ask nothing in the final summary.' if plan else ''))}
                finally:
                    logger.info('stage_timing stage=gemini_generation duration_ms=%.2f',
                                (time.perf_counter()-started)*1000)
                if raw['binding']['kind'] == 'github':
                    from app.github_evidence import validate_suggestions
                    validate_suggestions(value, raw['github'], sources)
                    await asyncio.to_thread(verify_github_chat, user, raw)
                # Re-check source availability before commit; SQL finish repeats under lock.
                stage = 'recheck_context'
                await op(user, 'context', sessionId=str(session_id))
                reply.update(sources={key: sources[key] for block in reply['blocks']
                                      for key in block['citations']}, superseded=context['superseded'])
                if agent_mode:
                    reply['steps'] = public_steps(tools)
                if plan:
                    reply['interview'] = interview_state
                stage = 'finish'
                return await op(user, 'finish', **args, reply=reply)
        except (Exception, asyncio.CancelledError) as error:
            # Never log questions, context, provider bodies or credential-bearing URLs.
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else (
                error.status if isinstance(error, ProviderResponseError) else getattr(error, 'status_code', None))
            reason = error.reason if isinstance(error, ProviderResponseError) else ''
            logger.warning('chat_failed stage=%s type=%s status=%s reason=%s', stage, type(error).__name__, status, reason)
            code = 'SOURCE_UNAVAILABLE' if isinstance(error, HTTPException) and error.status_code in (404, 409) else 'RESPONSE_UNAVAILABLE'
            try:
                await asyncio.shield(op(user, 'fail', **args, errorCode=code))
            except Exception:
                pass  # Durable lease expires even if persistence is unreachable.
            if isinstance(error, asyncio.CancelledError):
                raise
            if isinstance(error, HTTPException):
                raise error
            if isinstance(error, ProviderResponseError):
                if error.status == 429:
                    raise HTTPException(503, 'Dịch vụ tư vấn đang hết hạn mức Gemini. Hãy thử lại sau.') from None
                if error.status == 404:
                    raise HTTPException(503, 'Model tư vấn Gemini hiện không khả dụng. Kiểm tra ADVISOR_MODEL rồi thử lại.') from None
                if error.status in (400, 401, 403):
                    raise HTTPException(503, 'Cấu hình Gemini chưa được phép tạo câu trả lời. Kiểm tra API key/model.') from None
                if error.status in (500, 502, 503, 504):
                    raise HTTPException(503, 'Gemini đang quá tải (nhu cầu cao). Tin nhắn được giữ; hãy thử lại cùng lượt sau ít phút.') from None
                if error.reason == 'network':
                    raise HTTPException(503, 'Không kết nối được dịch vụ tư vấn. Tin nhắn được giữ; hãy thử lại cùng lượt.') from None
                raise HTTPException(503, 'Gemini không trả về câu trả lời hợp lệ. Tin nhắn được giữ; hãy thử lại cùng lượt.') from None
            if isinstance(error, TimeoutError):
                raise HTTPException(503, 'Lượt trả lời vượt quá thời gian cho phép. Tin nhắn được giữ; hãy thử lại cùng lượt.') from None
            if isinstance(error, ValueError) and stage == 'validate_reply':
                raise HTTPException(503, 'Câu trả lời của Gemini không qua được kiểm tra dẫn chứng. Tin nhắn được giữ; hãy thử lại cùng lượt.') from None
            raise HTTPException(503, 'Chưa thể trả lời. Tin nhắn được giữ; hãy thử lại cùng lượt.') from None

    return app


app = create_app()
