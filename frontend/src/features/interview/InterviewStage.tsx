import { useEffect, useRef, useState } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import { ArrowUp, Keyboard, LoaderCircle, Mic, RotateCcw, SkipForward, Square, Volume2 } from 'lucide-react';
import { MAX_RECORDING_SECONDS, PREPARE_SECONDS } from './api';
import { playQuestion } from './questionVoice';
import type { Playback } from './questionVoice';
import { useRecorder, WAVE_BARS } from './useRecorder';
import type { Recording } from './useRecorder';
import type { RecordingMetrics } from './voiceMetrics';

export type StageQuestion = { requestId: string; text: string; number: number | null; total: number; focus: string | null; language: 'vi' | 'en' };
type Phase = 'ready' | 'speaking' | 'preparing' | 'recording' | 'transcribing' | 'failed' | 'typing';
type Answer = { requestId: string; question: string; language: 'vi' | 'en' };

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
const RING = 2 * Math.PI * 58;

/**
 * The interview room for one question: the question is read aloud, the candidate gets a minute to think, recording
 * starts by itself and the answer is sent as soon as recording stops. Without a microphone the answer is typed.
 */
export function InterviewStage({ question, autoStart, micProblem, checkMic, speak, transcribe, onAnswer }: {
  question: StageQuestion; autoStart: boolean; micProblem: string | null; checkMic: () => Promise<string>;
  speak: () => Promise<Blob>; transcribe: (audio: Blob, metrics: RecordingMetrics | null, requestId: string) => Promise<string>;
  onAnswer: (answer: Answer) => void;
}) {
  const [phase, setPhase] = useState<Phase>(autoStart ? 'speaking' : 'ready');
  const [left, setLeft] = useState(PREPARE_SECONDS);
  const [error, setError] = useState('');
  const [typed, setTyped] = useState('');
  // One requestId per question: a re-recording replaces the stored analysis instead of adding one.
  const requestId = useRef(crypto.randomUUID());
  const playback = useRef<Playback | null>(null);
  const alive = useRef(true);
  const mic = useRef(micProblem);
  mic.current = micProblem;
  const recorder = useRecorder(recorded => { void finish(recorded); });
  useEffect(() => { alive.current = true; return () => { alive.current = false; playback.current?.stop(); }; }, []);

  useEffect(() => {
    if (phase !== 'speaking') return;
    const current = playQuestion(speak, question.number ? `${question.language === 'en' ? 'Question' : 'Câu hỏi'} ${question.number}. ${question.text}` : question.text, question.language);
    playback.current = current;
    void current.done.then(() => {
      if (!alive.current || playback.current !== current) return;
      playback.current = null;
      setPhase(old => old === 'speaking' ? (mic.current ? 'typing' : 'preparing') : old);
    });
    return () => { current.stop(); };
  }, [phase]);
  useEffect(() => {
    if (phase !== 'preparing') return;
    setLeft(PREPARE_SECONDS);
    const began = Date.now();
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, PREPARE_SECONDS - Math.floor((Date.now() - began) / 1000));
      setLeft(remaining);
      if (remaining === 0) { window.clearInterval(timer); void record(); }
    }, 250);
    return () => window.clearInterval(timer);
  }, [phase]);

  async function begin() {
    // The first action of an opened interview: ask for the microphone now, while the click still counts.
    if (micProblem === null) await checkMic();
    if (alive.current) setPhase('speaking');
  }
  async function record() {
    setError('');
    try {
      await recorder.start();
      if (alive.current) setPhase('recording');
    } catch (e) {
      if (alive.current) { setError(e instanceof Error ? e.message : 'Không bắt đầu ghi âm được.'); setPhase('typing'); }
    }
  }
  async function finish({ audio, timing }: Recording) {
    if (!alive.current) return;
    if (audio.size < 1024) { setError('Bản ghi quá ngắn. Hãy ghi âm lại.'); setPhase('failed'); return; }
    setPhase('transcribing');
    try {
      const text = await transcribe(audio, timing, requestId.current);
      if (alive.current) onAnswer({ requestId: requestId.current, question: text.slice(0, 4000), language: question.language });
    } catch (e) {
      if (alive.current) { setError(e instanceof Error ? e.message : 'Chưa chép lời được bản ghi âm.'); setPhase('failed'); }
    }
  }
  async function restart() {
    // Throw this take away and record again at once; the next take is sent as usual.
    await recorder.stop(false);
    if (alive.current) void record();
  }
  function sendTyped() {
    const text = typed.trim();
    if (text) onAnswer({ requestId: requestId.current, question: text.slice(0, 4000), language: question.language });
  }

  const label = question.number ? `Câu hỏi ${question.number}/${question.total}${question.focus ? ` · ${question.focus}` : ''}` : 'Câu hỏi tiếp theo';
  const level = phase === 'recording' ? recorder.levels[WAVE_BARS - 1] : 0;
  const ring = phase === 'preparing' ? RING * (1 - left / PREPARE_SECONDS) : phase === 'recording' ? RING * (1 - recorder.seconds / MAX_RECORDING_SECONDS) : 0;
  const orb = (icon: ReactNode) => <span className="interview-orb-core" style={{ '--level': level } as CSSProperties}>
    <svg className="interview-orb-ring" viewBox="0 0 128 128" aria-hidden="true">
      <circle cx="64" cy="64" r="58" />
      {(phase === 'preparing' || phase === 'recording') && <circle className="interview-orb-progress" cx="64" cy="64" r="58" strokeDasharray={RING} strokeDashoffset={ring} />}
    </svg>
    {icon}
  </span>;

  return <section className={`interview-stage interview-stage-${phase}`} aria-label="Phòng phỏng vấn">
    <header className="interview-stage-head">
      <span className="interview-stage-label">{label}</span>
      <span className="interview-stage-note">Ghi âm gửi Google Gemini để chép lời, không lưu lại. Dừng ghi là gửi câu trả lời.</span>
    </header>

    {phase === 'ready' && <div className="interview-stage-body">
      <button type="button" className="interview-orb" onClick={() => void begin()}>{orb(<Volume2 size={40} aria-hidden="true" />)}
        <span className="interview-orb-label">Nghe câu hỏi và bắt đầu</span></button>
      <p className="interview-stage-status">Câu hỏi được đọc thành tiếng, sau đó bạn có {PREPARE_SECONDS / 60} phút chuẩn bị trước khi micro tự bật.</p>
    </div>}

    {phase === 'speaking' && <div className="interview-stage-body">
      <div className="interview-orb is-static">{orb(<Volume2 size={40} aria-hidden="true" />)}
        <span className="interview-orb-label">Đang đọc câu hỏi…</span></div>
      <p className="interview-stage-status" role="status">Nghe câu hỏi; thời gian chuẩn bị bắt đầu khi đọc xong.</p>
      <div className="interview-stage-actions">
        <button type="button" className="button plain" onClick={() => { playback.current?.stop(); playback.current = null; setPhase(micProblem ? 'typing' : 'preparing'); }}>
          <SkipForward size={16} aria-hidden="true" /> Bỏ qua phần đọc</button>
      </div>
    </div>}

    {phase === 'preparing' && <div className="interview-stage-body">
      <button type="button" className="interview-orb" onClick={() => void record()}>{orb(<Mic size={44} aria-hidden="true" />)}
        <span className="interview-orb-label">Trả lời ngay</span></button>
      <p className="interview-stage-status"><span className="interview-stage-clock" role="timer" aria-label={`Còn ${left} giây chuẩn bị`}>{clock(left)}</span>
        Thời gian chuẩn bị. Hết giờ, micro tự bật để bạn trả lời.</p>
      <div className="interview-stage-actions">
        <button type="button" className="button plain" onClick={() => setPhase('speaking')}><Volume2 size={16} aria-hidden="true" /> Nghe lại câu hỏi</button>
      </div>
    </div>}

    {phase === 'recording' && <div className="interview-stage-body">
      <button type="button" className="interview-orb is-live" onClick={() => recorder.stop(true)}>{orb(<Square size={34} aria-hidden="true" />)}
        <span className="interview-orb-label">Dừng và gửi câu trả lời</span></button>
      <span className="interview-voice-wave" aria-hidden="true">{recorder.levels.map((value, i) =>
        <span key={i} style={{ height: `${Math.round(12 + value * 88)}%` }} />)}</span>
      <p className="interview-stage-status" role="status"><span className="interview-stage-clock">{clock(recorder.seconds)}</span>
        Đang ghi âm, tối đa {clock(MAX_RECORDING_SECONDS)}.</p>
      <div className="interview-stage-actions">
        <button type="button" className="button plain" onClick={() => void restart()}><RotateCcw size={16} aria-hidden="true" /> Ghi âm lại từ đầu</button>
      </div>
    </div>}

    {phase === 'transcribing' && <div className="interview-stage-body">
      <div className="interview-orb is-static">{orb(<LoaderCircle size={40} className="spin" aria-hidden="true" />)}
        <span className="interview-orb-label">Đang chép lời…</span></div>
      <p className="interview-stage-status" role="status">Đang chép lời và phân tích cách trình bày, rồi gửi câu trả lời.</p>
    </div>}

    {phase === 'failed' && <div className="interview-stage-body">
      <button type="button" className="interview-orb" onClick={() => void record()}>{orb(<Mic size={44} aria-hidden="true" />)}
        <span className="interview-orb-label">Ghi âm lại</span></button>
      <p className="match-error" role="alert">{error}</p>
      <div className="interview-stage-actions">
        <button type="button" className="button plain" onClick={() => { setError(''); setPhase('typing'); }}><Keyboard size={16} aria-hidden="true" /> Gõ câu trả lời</button>
      </div>
    </div>}

    {phase === 'typing' && <form className="interview-stage-typing" onSubmit={e => { e.preventDefault(); sendTyped(); }}>
      {(error || micProblem) && <p className="interview-stage-status" role="status">{error || micProblem}</p>}
      <div className="advisor-composer">
        <label className="sr-only" htmlFor="interview-answer">Câu trả lời của bạn</label>
        <textarea id="interview-answer" value={typed} maxLength={4000} rows={3} placeholder="Nhập câu trả lời của bạn…" onChange={e => setTyped(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); sendTyped(); } }} />
        <button type="submit" className="advisor-send" aria-label="Gửi câu trả lời" disabled={!typed.trim()}><ArrowUp size={20} /></button>
      </div>
    </form>}
  </section>;
}
