import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Mic, PanelLeft, Plus, Timer, Trash2, Volume2 } from 'lucide-react';
import { ApiError } from '../../shared/api/client';
import { AdvisorReply } from '../../shared/ui/AdvisorReply';
import { AgentSourcePicker, emptyPicked } from '../../shared/ui/AgentSourcePicker';
import { INTERVIEW_START, PREPARE_SECONDS, agentChoices, createInterview, deleteSession, listInterviews, readSession, sendMessage, speakQuestion, transcribeAnswer } from './api';
import { AnswerScore } from './AnswerScore';
import { InterviewStage } from './InterviewStage';
import type { StageQuestion } from './InterviewStage';
import { checkMicrophone } from './useRecorder';
import { VoiceFeedback } from './VoiceFeedback';
import type { AgentChoices, ChatSession, ChatTurn, PickKind, VoiceAnswer } from './api';

type Body = { requestId: string; question: string; language: 'vi' | 'en' };
const noChoices: AgentChoices = { choices: { cv: [], matching: [], github: [] }, githubUnusable: 0 };
const focusLabel = { applied: 'Ứng dụng trong dự án', concept: 'Kiến thức công nghệ' } as const;

/** The question a completed, not-final interview turn asks, if any: what the interview room works on. */
function openQuestion(turn: ChatTurn | undefined): StageQuestion | null {
  const interview = turn?.reply?.interview;
  if (!turn || turn.state !== 'COMPLETED' || !interview || interview.final) return null;
  const text = [...(turn.reply?.blocks ?? [])].reverse().find(block => block.kind === 'question' && block.text.trim())?.text;
  return text ? { requestId: turn.request_id, text, number: interview.questionNumber, total: interview.total,
    focus: interview.focus ? focusLabel[interview.focus] : null, language: turn.language } : null;
}

/**
 * "Luyện tập phỏng vấn": mock interviews on the candidate's CV and real repositories. The server plans
 * each step and scores answers; this panel only shows the questions, scores and the final summary.
 */
export function InterviewPracticePanel({ active = true }: { active?: boolean }) {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [selected, setSelected] = useState<ChatSession | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [questionCount, setQuestionCount] = useState(5);
  const [title, setTitle] = useState('');
  const [data, setData] = useState<AgentChoices>(noChoices);
  const [picked, setPicked] = useState<Record<PickKind, string[]>>(emptyPicked);
  const [answer, setAnswer] = useState('');
  const [historyOpen, setHistoryOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');
  const [moreSessions, setMoreSessions] = useState(false);
  const [moreTurns, setMoreTurns] = useState(false);
  const [pending, setPending] = useState<Body | null>(null);
  const creation = useRef<string | null>(null);
  const [voices, setVoices] = useState<Record<string, VoiceAnswer>>({});
  // null until asked; '' when the microphone works, otherwise why answers are typed instead.
  const [micProblem, setMicProblem] = useState<string | null>(null);
  // A question that arrived while the candidate is here is read aloud at once; an opened old one waits for a click.
  const [autoFor, setAutoFor] = useState<string | null>(null);
  const alive = useRef(true);
  const loaded = useRef(false);
  const scrollArea = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => () => { alive.current = false; }, []);
  useEffect(() => {
    // Load once, when the screen is first shown.
    if (!active || loaded.current) return;
    loaded.current = true;
    void listInterviews().then(items => { if (alive.current) { setSessions(items); setMoreSessions(items.length === 20); } })
      .catch(e => { if (alive.current) setError(String(e.message)); });
    void agentChoices().then(value => { if (alive.current) setData(value); })
      .catch(e => { if (alive.current) setError(String(e.message)); });
  }, [active]);
  useEffect(() => {
    // The setup form reads top-down; only a running interview follows the newest turn.
    const area = scrollArea.current;
    if (area && (turns.length || pending)) area.scrollTop = area.scrollHeight;
  }, [turns.at(-1)?.request_id, generating, pending]);
  useEffect(() => {
    const area = input.current;
    if (area) { area.style.height = 'auto'; area.style.height = `${Math.min(area.scrollHeight, 200)}px`; }
  }, [answer]);
  async function run(task: () => Promise<void>) {
    if (busy) return;
    setBusy(true); setError('');
    try { await task(); }
    catch (e) { if (alive.current) setError(e instanceof Error ? e.message : 'Không thể hoàn tất yêu cầu.'); }
    finally { if (alive.current) setBusy(false); }
  }
  async function open(session: ChatSession) {
    await run(async () => {
      const value = await readSession(session.id);
      if (alive.current) { setSelected(value.session); setTurns(value.turns); setPending(null); setAnswer(''); setMoreTurns(value.turns.length === 20); }
    });
  }
  async function send(body: Body) {
    setPending(body); setGenerating(true);
    let started = Boolean(selected);
    await run(async () => {
      let current = selected;
      if (!current) {
        creation.current ||= crypto.randomUUID();
        try {
          current = await createInterview(creation.current, title.trim() || 'Phỏng vấn thử',
            { cvRevisionIds: picked.cv, taskIds: picked.matching, githubJobIds: picked.github }, questionCount);
        } catch (e) {
          if (e instanceof ApiError && e.status === 404) throw new ApiError(
            'Một nguồn đã chọn không còn dùng được: CV/kết quả đã bị xóa hoặc kết nối GitHub đã hết hạn. Hãy kết nối lại GitHub hoặc bỏ chọn nguồn đó.');
          throw e;
        }
        if (!alive.current) return;
        const created = current;
        started = true;
        setSelected(created); setSessions(old => [created, ...old.filter(s => s.id !== created.id)]);
        setMoreTurns(false); creation.current = null;
      }
      try {
        const turn = await sendMessage(current.id, body);
        if (alive.current) {
          setTurns(old => [...old.filter(t => t.request_id !== turn.request_id), turn]); setPending(null); setAnswer(''); setAutoFor(turn.request_id);
        }
      } catch (e) {
        // The server may have finished even if the HTTP reply was lost; keep the same requestId for retry.
        try {
          const value = await readSession(current.id);
          if (alive.current) {
            setTurns(value.turns); setMoreTurns(value.turns.length === 20);
            if (value.turns.some(t => t.request_id === body.requestId && t.state === 'COMPLETED')) {
              setPending(null); setAnswer(''); return;
            }
          }
        } catch { /* The original failure remains visible. */ }
        throw e;
      }
    });
    // A failed start leaves no session: show the setup again instead of a stuck pending message.
    if (alive.current) { setGenerating(false); if (!started) setPending(null); }
  }
  function toggle(group: PickKind, id: string) {
    creation.current = null;
    setPicked(old => ({ ...old, [group]: old[group].includes(id) ? old[group].filter(v => v !== id) : [...old[group], id] }));
  }
  function newInterview() {
    setSelected(null); setTurns([]); setPending(null); setAnswer(''); setTitle(''); setError('');
    setMoreTurns(false); creation.current = null; setHistoryOpen(false);
  }
  const latest = turns.at(-1);
  const running = latest?.state === 'RUNNING';
  const state = [...turns].reverse().find(t => t.reply?.interview)?.reply?.interview ?? null;
  const finished = Boolean(state?.final);
  const scores = turns.flatMap(turn => turn.reply?.interview?.score != null && turn.reply.interview.answeredQuestion != null
    ? [{ question: turn.reply.interview.answeredQuestion, score: turn.reply.interview.score }] : []);
  const fluency = turns.flatMap(turn => {
    const delivery = (turn.voice ?? voices[turn.request_id])?.delivery;
    const question = turn.reply?.interview?.answeredQuestion;
    return delivery && question != null ? [`câu ${question}: ${delivery.fluency}/5`] : [];
  });
  const question = finished ? null : openQuestion(latest);
  async function microphone() { const problem = await checkMicrophone(); if (alive.current) setMicProblem(problem); return problem; }
  const answerBody = () => ({ requestId: crypto.randomUUID(), question: answer.trim(), language: latest?.language || 'vi' });
  const canStart = !busy && !pending && !selected && picked.cv.length > 0;
  const canSend = !busy && !pending && !running && Boolean(selected) && Boolean(answer.trim());
  const progress = !selected ? 'Thiết lập buổi phỏng vấn' : finished ? 'Đã tổng kết'
    : state?.questionNumber ? `Câu hỏi ${state.questionNumber}/${state.total}` : `${selected.context.interview?.questionCount ?? ''} câu hỏi`;
  return <section className={`advisor-page advisor-chatgpt interview-page ${historyOpen ? 'advisor-history-open' : ''}`}>
    <header className="advisor-toolbar">
      <button className="icon-button" aria-label="Các buổi phỏng vấn" aria-expanded={historyOpen} onClick={() => setHistoryOpen(v => !v)}><PanelLeft size={20} /></button>
      <div className="advisor-toolbar-title"><strong>{selected?.title || 'Luyện tập phỏng vấn'}</strong><span>{progress}</span></div>
      <button className="icon-button" aria-label="Buổi phỏng vấn mới" disabled={busy} onClick={newInterview}><Plus size={21} /></button>
      {selected && <button className="icon-button" aria-label="Xóa buổi phỏng vấn" disabled={busy} onClick={() => void run(async () => {
        await deleteSession(selected.id); if (alive.current) { setSessions(old => old.filter(s => s.id !== selected.id)); newInterview(); }
      })}><Trash2 size={18} /></button>}
    </header>
    <div className="advisor-layout">
      {historyOpen && <aside className="advisor-sidebar" aria-label="Các buổi phỏng vấn">
        <button className="button secondary" disabled={busy} onClick={newInterview}><Plus size={16} /> Buổi phỏng vấn mới</button>
        <span className="caption">Buổi phỏng vấn gần đây</span>
        {!sessions.length && <p className="caption">Chưa có buổi phỏng vấn.</p>}
        {sessions.map(item => <button key={item.id} className="advisor-history-item" aria-pressed={selected?.id === item.id} disabled={busy} onClick={() => {
          void open(item).then(() => setHistoryOpen(false));
        }}>{item.title} · {new Date(item.created_at).toLocaleDateString('vi-VN')}</button>)}
        {moreSessions && <button className="button plain" disabled={busy} onClick={() => void run(async () => {
          const items = await listInterviews(sessions.at(-1)?.id); if (alive.current) { setSessions(old => [...old, ...items]); setMoreSessions(items.length === 20); }
        })}>Thêm buổi phỏng vấn</button>}
      </aside>}
      <div className="advisor-conversation" aria-busy={busy}>
        <div className="advisor-messages" ref={scrollArea} aria-live="polite" role="log" aria-label="Nội dung phỏng vấn">
          {!selected && !pending && <div className="interview-setup">
            <div className="interview-setup-intro">
              <h2>Luyện tập phỏng vấn kỹ thuật</h2>
              <p>Agent đọc CV của bạn, repo GitHub và kết quả đối chiếu nếu bạn chọn, rồi hỏi về công nghệ và dự án thật trong đó, từng câu một.</p>
              <ol className="interview-steps">
                <li><Volume2 size={20} aria-hidden="true" /><strong>AI đọc câu hỏi</strong><span>Câu hỏi được đọc thành tiếng và hiện bằng chữ.</span></li>
                <li><Timer size={20} aria-hidden="true" /><strong>{PREPARE_SECONDS / 60} phút chuẩn bị</strong><span>Hết giờ, micro tự bật. Sẵn sàng sớm thì trả lời ngay.</span></li>
                <li><Mic size={20} aria-hidden="true" /><strong>Trả lời bằng giọng nói</strong><span>Dừng ghi là câu trả lời được gửi; điểm 1–5 và nhận xét cách nói hiện ngay dưới câu trả lời.</span></li>
              </ol>
            </div>
            <div className="advisor-form interview-setup-form">
              <label htmlFor="interview-title">Tên buổi phỏng vấn (tùy chọn)</label>
              <input id="interview-title" value={title} maxLength={120} disabled={busy} onChange={e => { setTitle(e.target.value); creation.current = null; }} />
              <label htmlFor="interview-count">Số câu hỏi</label>
              <select id="interview-count" value={questionCount} disabled={busy} onChange={e => { setQuestionCount(Number(e.target.value)); creation.current = null; }}>
                {[3, 4, 5, 6, 7, 8, 9, 10].map(n => <option key={n} value={n}>{n} câu</option>)}</select>
              <div className="advisor-agent-sources"><AgentSourcePicker data={data} picked={picked} disabled={busy} onToggle={toggle} /></div>
              <p className="caption">Agent chỉ đọc các nguồn đã chọn và gửi phần liên quan cho Google Gemini. Không thể thêm nguồn sau khi bắt đầu.</p>
              <button type="button" className="button primary" disabled={!canStart}
                onClick={() => void microphone().then(() => send({ requestId: crypto.randomUUID(), question: INTERVIEW_START, language: 'vi' }))}>
                {picked.cv.length ? 'Bắt đầu phỏng vấn' : 'Chọn ít nhất 1 CV để bắt đầu'}</button>
            </div>
          </div>}
          {moreTurns && selected && <button className="button plain" disabled={busy} onClick={() => void run(async () => {
            const value = await readSession(selected.id, turns[0]?.id); if (alive.current) { setTurns(old => [...value.turns, ...old]); setMoreTurns(value.turns.length === 20); }
          })}>Lượt cũ hơn</button>}
          {turns.map(turn => <article key={turn.request_id} className="advisor-turn">
            <div className="advisor-user-message"><span className="sr-only">Bạn: </span>{turn.question}</div>
            {turn.reply?.interview?.score != null && turn.reply.interview.answeredQuestion != null
              && <AnswerScore question={turn.reply.interview.answeredQuestion} score={turn.reply.interview.score} />}
            <VoiceFeedback voice={turn.voice ?? voices[turn.request_id] ?? null} />
            {turn.reply && <AdvisorReply reply={turn.reply}
              onCopy={text => void run(async () => { await navigator.clipboard.writeText(text); })}
              header={<>
                {turn.reply.interview?.final && <div className="advisor-interview-final"><strong>Tổng kết buổi phỏng vấn</strong>
                  {scores.length > 0 && <p><span>Điểm từng câu:</span> {scores.map(s => <span key={s.question} className="interview-chip">câu {s.question}: {s.score}/5</span>)}</p>}
                  {fluency.length > 0 && <p><span>Độ trôi chảy khi nói:</span> {fluency.join(' → ')}</p>}</div>}
              </>}
              blockTag={kind => turn.reply?.interview?.questionNumber != null && kind === 'question'
                ? <small className="advisor-source-tag advisor-interview-question">Câu hỏi {turn.reply.interview.questionNumber}/{turn.reply.interview.total}
                  {turn.reply.interview.focus && ` · ${focusLabel[turn.reply.interview.focus]}`}</small> : null} />}
            {turn.state === 'FAILED' && <p className="warning-text">Lượt này chưa hoàn tất. {turn.error_code === 'SOURCE_UNAVAILABLE' ? 'Nguồn không còn truy cập được; hãy tạo buổi phỏng vấn mới.' : 'Bạn có thể thử lại.'}</p>}
            {turn.state === 'RUNNING' && <p role="status">Đang xử lý hoặc chờ phục hồi lượt bị ngắt…</p>}
          </article>)}
          {pending && !turns.some(t => t.request_id === pending.requestId) && <div className="advisor-user-message">{pending.question}</div>}
          {generating && <p className="advisor-thinking" role="status"><span /> {selected ? 'Đang chấm và chuẩn bị câu hỏi…' : 'Đang đọc hồ sơ và chuẩn bị câu hỏi…'}</p>}
        </div>
        {selected && <div className="advisor-composer-dock">
          {error && <p className="match-error" role="alert">{error}</p>}
          {running && <button className="button plain" disabled={busy} onClick={() => void open(selected)}>Cập nhật trạng thái</button>}
          {(pending || latest?.state === 'FAILED') && !busy && <button className="button plain" disabled={running || latest?.error_code === 'SOURCE_UNAVAILABLE'} onClick={() => {
            const body = pending ?? (latest ? { requestId: latest.request_id, question: latest.question, language: latest.language } : null);
            if (body) void send(body);
          }}>Thử lại cùng lượt</button>}
          {question && !pending && !running && <InterviewStage key={question.requestId} question={question} autoStart={autoFor === question.requestId}
            micProblem={micProblem} checkMic={microphone} speak={() => speakQuestion(selected.id, question.requestId)}
            transcribe={async (audio, metrics, requestId) => {
              const result = await transcribeAnswer(selected.id, audio, question.language, requestId, metrics);
              const voice = result.voice;
              if (voice && alive.current) setVoices(old => ({ ...old, [requestId]: voice }));
              return result.text;
            }}
            onAnswer={body => void send(body)} />}
          {finished && <form className="advisor-composer" onSubmit={e => { e.preventDefault(); if (canSend) void send(answerBody()); }}>
            <label className="sr-only" htmlFor="interview-followup">Câu hỏi thêm về buổi phỏng vấn</label>
            <textarea ref={input} id="interview-followup" value={answer} maxLength={4000} disabled={busy || !!pending || running} onChange={e => setAnswer(e.target.value)} rows={2}
              placeholder="Hỏi thêm về buổi phỏng vấn…" onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); if (canSend) void send(answerBody()); }
              }} />
            <button type="submit" className="advisor-send" aria-label="Gửi câu hỏi" disabled={!canSend}><ArrowUp size={20} /></button>
          </form>}
          <p className="advisor-footnote">Điểm và nhận xét do AI tạo để luyện tập, không phải kết quả tuyển dụng.</p>
        </div>}
        {!selected && error && <p className="match-error" role="alert">{error}</p>}
      </div>
    </div>
  </section>;
}
