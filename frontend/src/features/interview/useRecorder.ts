import { useEffect, useRef, useState } from 'react';
import { MAX_RECORDING_SECONDS } from './api';
import { createPauseTracker, rms } from './voiceMetrics';
import type { RecordingMetrics } from './voiceMetrics';

const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
export const WAVE_BARS = 24;
const silence = () => Array.from({ length: WAVE_BARS }, () => 0);

export type Recording = { audio: Blob; timing: RecordingMetrics | null };

export const recordingSupported = () => typeof window !== 'undefined' && typeof MediaRecorder !== 'undefined'
  && Boolean(navigator.mediaDevices?.getUserMedia);

export function microphoneError(error: unknown) {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'Trình duyệt chưa cho phép dùng micro. Hãy cho phép micro rồi thử lại, hoặc gõ câu trả lời.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Không tìm thấy micro trên thiết bị này.';
  if (name === 'NotReadableError') return 'Micro đang được ứng dụng khác sử dụng.';
  return 'Không bắt đầu ghi âm được. Bạn có thể gõ câu trả lời.';
}

/**
 * Asks for the microphone once (while the user's click is still active) and releases it at once, so the permission
 * prompt appears when the interview starts rather than in the middle of it. Returns an error message or ''.
 */
export async function checkMicrophone(): Promise<string> {
  if (!recordingSupported()) return 'Trình duyệt này chưa hỗ trợ ghi âm; bạn sẽ gõ câu trả lời.';
  try {
    const media = await navigator.mediaDevices.getUserMedia({ audio: true });
    media.getTracks().forEach(track => track.stop());
    return '';
  } catch (error) { return microphoneError(error); }
}

/**
 * Records one spoken answer (max 2 minutes) and hands it to `onRecorded` with the timing measured from the microphone
 * level (speaking time, pauses). The microphone is opened only while recording; nothing is kept in the browser.
 */
export function useRecorder(onRecorded: (recording: Recording) => void) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  // Recent microphone levels (0..1), newest last: drives the live wave and the mic pulse.
  const [levels, setLevels] = useState<number[]>(silence);
  // The take in progress: its recorder, whether to throw it away, its own cleanup and a promise for its end.
  const take = useRef<{ recorder: MediaRecorder; discard: boolean; release: () => void; ended: Promise<void> } | null>(null);
  const alive = useRef(true);
  const handler = useRef(onRecorded);
  handler.current = onRecorded;

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      const current = take.current;
      if (current) { current.discard = true; if (current.recorder.state === 'recording') current.recorder.stop(); current.release(); }
    };
  }, []);

  /** Starts recording; rejects with a user-facing message when the microphone cannot be used. */
  async function start() {
    let media: MediaStream;
    try { media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
    catch (error) { throw new Error(microphoneError(error)); }
    if (!alive.current) { media.getTracks().forEach(track => track.stop()); return; }
    const mimeType = formats.find(type => MediaRecorder.isTypeSupported(type));
    const next = new MediaRecorder(media, { ...(mimeType ? { mimeType } : {}), audioBitsPerSecond: 32000 });
    const chunks: Blob[] = [];
    let poll: number | undefined, timer: number | undefined, context: AudioContext | null = null;
    // Each take releases only its own microphone, meter and timer, even if a new take has already started.
    const release = () => {
      window.clearInterval(timer); window.clearInterval(poll);
      if (context) { void context.close().catch(() => undefined); context = null; }
      media.getTracks().forEach(track => track.stop());
    };
    let ended: () => void = () => undefined;
    const current = { recorder: next, discard: false, release, ended: new Promise<void>(resolve => { ended = resolve; }) };
    // Timing is optional: without Web Audio the answer is still transcribed and analysed by Gemini.
    let tracker: ReturnType<typeof createPauseTracker> | null = null;
    try {
      const audioContext = new AudioContext();
      context = audioContext;
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 1024;
      audioContext.createMediaStreamSource(media).connect(analyser);
      const samples = new Float32Array(analyser.fftSize);
      const meterTracker = createPauseTracker();
      let last = performance.now(), tick = 0;
      poll = window.setInterval(() => {
        analyser.getFloatTimeDomainData(samples);
        const now = performance.now(), level = rms(samples);
        meterTracker.sample(level, now - last); last = now;
        // Speech RMS is roughly 0.02-0.3; a square root keeps quiet speech visible.
        if (++tick % 2 === 0) setLevels(old => [...old.slice(1), Math.min(1, Math.sqrt(level / 0.25))]);
      }, 50);
      tracker = meterTracker;
    } catch { tracker = null; }
    next.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
    next.onstop = () => {
      release();
      const latest = take.current === current;
      if (latest) take.current = null;
      if (alive.current && latest) setRecording(false);
      ended();
      if (current.discard || !alive.current) return;
      const timing = tracker?.result() ?? null;
      handler.current({ audio: new Blob(chunks, { type: (next.mimeType || mimeType || 'audio/webm').split(';')[0] }),
        timing: timing && timing.durationMs >= 1000 ? timing : null });
    };
    take.current = current;
    next.start(1000);
    setSeconds(0); setLevels(silence()); setRecording(true);
    const began = Date.now();
    timer = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - began) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_RECORDING_SECONDS && next.state === 'recording') next.stop();
    }, 250);
  }
  /** Stops recording (keep=false throws the audio away); resolves once the take has fully ended. */
  function stop(keep: boolean): Promise<void> {
    const current = take.current;
    if (!current) return Promise.resolve();
    current.discard = !keep;
    if (current.recorder.state === 'recording') current.recorder.stop();
    return current.ended;
  }
  return { recording, seconds, levels, start, stop };
}
