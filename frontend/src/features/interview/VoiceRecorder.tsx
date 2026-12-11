import { useEffect, useRef, useState } from 'react';
import type { CSSProperties } from 'react';
import { LoaderCircle, Mic, Square, X } from 'lucide-react';
import { MAX_RECORDING_SECONDS } from './api';
import { createPauseTracker, rms } from './voiceMetrics';
import type { RecordingMetrics } from './voiceMetrics';

type Phase = 'idle' | 'recording' | 'transcribing';
const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
const BARS = 24;
const silence = () => Array.from({ length: BARS }, () => 0);
const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

function microphoneError(error: unknown) {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'Trình duyệt chưa cho phép dùng micro. Hãy cho phép micro rồi thử lại, hoặc gõ câu trả lời.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Không tìm thấy micro trên thiết bị này.';
  if (name === 'NotReadableError') return 'Micro đang được ứng dụng khác sử dụng.';
  return 'Không bắt đầu ghi âm được. Bạn có thể gõ câu trả lời.';
}

/**
 * Records one spoken answer (max 2 minutes) and hands it to `transcribe` with the timing measured from the
 * microphone level (speaking time, pauses). The microphone is requested only when the user presses the
 * button and released as soon as recording stops; nothing is kept in the browser.
 */
export function VoiceRecorder({ disabled, transcribe, onText }: {
  disabled: boolean; transcribe: (audio: Blob, metrics: RecordingMetrics | null) => Promise<string>; onText: (text: string) => void;
}) {
  const [phase, setPhase] = useState<Phase>('idle');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState('');
  // Recent microphone levels (0..1), newest last: drives the live wave and the mic pulse.
  const [levels, setLevels] = useState<number[]>(silence);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const meter = useRef<{ context: AudioContext; poll: number } | null>(null);
  const discard = useRef(false);
  const alive = useRef(true);
  const supported = typeof window !== 'undefined' && typeof MediaRecorder !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia);

  function release() {
    window.clearInterval(timer.current);
    if (meter.current) { window.clearInterval(meter.current.poll); void meter.current.context.close().catch(() => undefined); meter.current = null; }
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
  }
  useEffect(() => () => {
    alive.current = false; discard.current = true;
    if (recorder.current?.state === 'recording') recorder.current.stop();
    release();
  }, []);

  async function start() {
    setError('');
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (!alive.current) { media.getTracks().forEach(track => track.stop()); return; }
      const mimeType = formats.find(type => MediaRecorder.isTypeSupported(type));
      const next = new MediaRecorder(media, { ...(mimeType ? { mimeType } : {}), audioBitsPerSecond: 32000 });
      const chunks: Blob[] = [];
      // Timing is optional: without Web Audio the answer is still transcribed and analysed by Gemini.
      let tracker: ReturnType<typeof createPauseTracker> | null = null;
      try {
        const context = new AudioContext();
        const analyser = context.createAnalyser();
        analyser.fftSize = 1024;
        context.createMediaStreamSource(media).connect(analyser);
        const samples = new Float32Array(analyser.fftSize);
        const meterTracker = createPauseTracker();
        let last = performance.now(), tick = 0;
        const poll = window.setInterval(() => {
          analyser.getFloatTimeDomainData(samples);
          const now = performance.now(), level = rms(samples);
          meterTracker.sample(level, now - last); last = now;
          // Speech RMS is roughly 0.02-0.3; a square root keeps quiet speech visible.
          if (++tick % 2 === 0) setLevels(old => [...old.slice(1), Math.min(1, Math.sqrt(level / 0.25))]);
        }, 50);
        tracker = meterTracker; meter.current = { context, poll };
      } catch { tracker = null; }
      next.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      next.onstop = () => {
        release();
        if (discard.current || !alive.current) { if (alive.current) setPhase('idle'); return; }
        const timing = tracker?.result() ?? null;
        void finish(new Blob(chunks, { type: (next.mimeType || mimeType || 'audio/webm').split(';')[0] }),
          timing && timing.durationMs >= 1000 ? timing : null);
      };
      stream.current = media; recorder.current = next; discard.current = false;
      next.start(1000);
      setSeconds(0); setLevels(silence()); setPhase('recording');
      const began = Date.now();
      timer.current = window.setInterval(() => {
        const elapsed = Math.floor((Date.now() - began) / 1000);
        setSeconds(elapsed);
        if (elapsed >= MAX_RECORDING_SECONDS && next.state === 'recording') next.stop();
      }, 250);
    } catch (e) {
      release();
      if (alive.current) { setPhase('idle'); setError(microphoneError(e)); }
    }
  }
  function stop(keep: boolean) {
    discard.current = !keep;
    if (recorder.current?.state === 'recording') recorder.current.stop();
  }
  async function finish(audio: Blob, timing: RecordingMetrics | null) {
    if (audio.size < 1024) { setPhase('idle'); setError('Bản ghi quá ngắn. Hãy nói rồi bấm dừng.'); return; }
    setPhase('transcribing');
    try {
      const text = await transcribe(audio, timing);
      if (alive.current) onText(text);
    } catch (e) {
      if (alive.current) setError(e instanceof Error ? e.message : 'Chưa chép lời được bản ghi âm.');
    } finally {
      if (alive.current) setPhase('idle');
    }
  }

  if (!supported) return <p className="caption interview-voice">Trình duyệt này chưa hỗ trợ ghi âm; bạn có thể gõ câu trả lời.</p>;
  return <div className="interview-voice">
    {phase === 'idle' && <button key="record" type="button" className="button secondary" disabled={disabled} onClick={() => void start()}>
      <Mic size={16} aria-hidden="true" /> Trả lời bằng giọng nói</button>}
    {phase === 'recording' && <>
      <span className="interview-voice-meter">
        <span className="interview-voice-mic" aria-hidden="true" style={{ '--level': levels[BARS - 1] } as CSSProperties}><Mic size={16} /></span>
        <span className="interview-voice-wave" aria-hidden="true">{levels.map((level, i) =>
          <span key={i} style={{ height: `${Math.round(12 + level * 88)}%` }} />)}</span>
        <span className="interview-voice-live" role="status">Đang ghi âm {clock(seconds)} / {clock(MAX_RECORDING_SECONDS)}</span>
      </span>
      <span className="interview-voice-actions">
        <button key="stop" type="button" className="button primary" onClick={() => stop(true)}><Square size={14} aria-hidden="true" /> Dừng và chép lời</button>
        <button type="button" className="button plain" onClick={() => stop(false)}><X size={16} aria-hidden="true" /> Hủy</button>
      </span>
    </>}
    {phase === 'transcribing' && <span className="interview-voice-live" role="status">
      <LoaderCircle size={16} className="spin" aria-hidden="true" /> Đang chép lời và phân tích cách trình bày…</span>}
    <span className="caption">Ghi âm được gửi Google Gemini để chép lời, không được lưu. Bạn sửa lại chữ trước khi gửi.</span>
    {error && <p className="match-error" role="alert">{error}</p>}
  </div>;
}
