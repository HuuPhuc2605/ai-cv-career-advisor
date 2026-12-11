import { useEffect, useRef, useState } from 'react';
import { LoaderCircle, Mic, Square, X } from 'lucide-react';
import { MAX_RECORDING_SECONDS } from './api';

type Phase = 'idle' | 'recording' | 'transcribing';
const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

function microphoneError(error: unknown) {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'Trình duyệt chưa cho phép dùng micro. Hãy cho phép micro rồi thử lại, hoặc gõ câu trả lời.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Không tìm thấy micro trên thiết bị này.';
  if (name === 'NotReadableError') return 'Micro đang được ứng dụng khác sử dụng.';
  return 'Không bắt đầu ghi âm được. Bạn có thể gõ câu trả lời.';
}

/**
 * Records one spoken answer (max 2 minutes) and hands it to `transcribe`. The microphone is requested only
 * when the user presses the button and released as soon as recording stops; nothing is kept in the browser.
 */
export function VoiceRecorder({ disabled, transcribe, onText }: {
  disabled: boolean; transcribe: (audio: Blob) => Promise<string>; onText: (text: string) => void;
}) {
  const [phase, setPhase] = useState<Phase>('idle');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState('');
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const discard = useRef(false);
  const alive = useRef(true);
  const supported = typeof window !== 'undefined' && typeof MediaRecorder !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia);

  function release() {
    window.clearInterval(timer.current);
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
      next.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      next.onstop = () => {
        release();
        if (discard.current || !alive.current) { if (alive.current) setPhase('idle'); return; }
        void finish(new Blob(chunks, { type: (next.mimeType || mimeType || 'audio/webm').split(';')[0] }));
      };
      stream.current = media; recorder.current = next; discard.current = false;
      next.start(1000);
      setSeconds(0); setPhase('recording');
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
  async function finish(audio: Blob) {
    if (audio.size < 1024) { setPhase('idle'); setError('Bản ghi quá ngắn. Hãy nói rồi bấm dừng.'); return; }
    setPhase('transcribing');
    try {
      const text = await transcribe(audio);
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
      <span className="interview-voice-live" role="status"><span aria-hidden="true" /> Đang ghi âm {clock(seconds)} / {clock(MAX_RECORDING_SECONDS)}</span>
      <button key="stop" type="button" className="button primary" onClick={() => stop(true)}><Square size={14} aria-hidden="true" /> Dừng và chép lời</button>
      <button type="button" className="button plain" onClick={() => stop(false)}><X size={16} aria-hidden="true" /> Hủy</button>
    </>}
    {phase === 'transcribing' && <span className="interview-voice-live" role="status">
      <LoaderCircle size={16} className="spin" aria-hidden="true" /> Đang chép lời…</span>}
    <span className="caption">Ghi âm được gửi Google Gemini để chép lời, không được lưu. Bạn sửa lại chữ trước khi gửi.</span>
    {error && <p className="match-error" role="alert">{error}</p>}
  </div>;
}
