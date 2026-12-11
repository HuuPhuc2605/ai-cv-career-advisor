// Timing of a spoken answer, measured in the browser from the microphone level while recording.
// Only these four numbers leave the browser with the audio; they are a rough guide, not a judgement.

export type RecordingMetrics = { durationMs: number; speakingMs: number; pauses: number; longestPauseMs: number };

/** A silence at least this long between two spoken parts counts as a pause. */
export const PAUSE_MS = 700;

/**
 * Feed it the RMS level of the microphone every few milliseconds. Speech is a level clearly above the
 * quietest level heard so far (the room's noise floor), so a quiet room and a noisy one both work.
 * Silence before the first word and after the last word is not a pause.
 */
export function createPauseTracker(minLevel = 0.012) {
  let durationMs = 0, speakingMs = 0, pauses = 0, longestPauseMs = 0;
  let silenceMs = 0, spoke = false, floor = Number.POSITIVE_INFINITY;
  return {
    sample(level: number, elapsedMs: number) {
      if (!Number.isFinite(level) || level < 0 || !(elapsedMs > 0)) return;
      durationMs += elapsedMs;
      floor = Math.min(floor * 1.002 + 1e-5, level); // the floor slowly rises again if the room gets louder
      // Capped so that clear speech counts even if the recording started mid-word (no quiet sample yet).
      if (level >= Math.max(minLevel, Math.min(floor * 3, 0.05))) {
        if (spoke && silenceMs >= PAUSE_MS) { pauses += 1; longestPauseMs = Math.max(longestPauseMs, silenceMs); }
        spoke = true; silenceMs = 0; speakingMs += elapsedMs;
      } else if (spoke) silenceMs += elapsedMs;
    },
    result(): RecordingMetrics {
      return { durationMs: Math.round(durationMs), speakingMs: Math.round(speakingMs), pauses, longestPauseMs: Math.round(longestPauseMs) };
    },
  };
}

export function rms(samples: Float32Array): number {
  let sum = 0;
  for (const value of samples) sum += value * value;
  return samples.length ? Math.sqrt(sum / samples.length) : 0;
}
