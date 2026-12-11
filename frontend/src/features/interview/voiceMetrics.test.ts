import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createPauseTracker, rms } from './voiceMetrics.ts';

function feed(levels: [number, number][]) {
  const tracker = createPauseTracker();
  for (const [level, ms] of levels) for (let t = 0; t < ms; t += 50) tracker.sample(level, 50);
  return tracker.result();
}

test('pauses are silences of 0.7 s or more between spoken parts', () => {
  const quiet = 0.002, voice = 0.08;
  const result = feed([[quiet, 500], [voice, 2000], [quiet, 400], [voice, 1000], [quiet, 1500], [voice, 1000], [quiet, 2000]]);
  assert.equal(result.durationMs, 8400);
  assert.equal(result.speakingMs, 4000);
  assert.equal(result.pauses, 1); // the 0.4 s gap is not a pause; leading and trailing silence are ignored
  assert.equal(result.longestPauseMs, 1500);
});

test('speech is found in a noisy room and when recording starts mid-word', () => {
  const noisy = feed([[0.02, 1000], [0.09, 1000], [0.02, 1000], [0.09, 1000]]);
  assert.equal(noisy.speakingMs, 2000);
  assert.equal(noisy.pauses, 1);
  const midWord = feed([[0.1, 1000], [0.002, 300], [0.1, 500]]);
  assert.equal(midWord.speakingMs, 1500);
});

test('bad samples are ignored and rms is the root mean square', () => {
  const tracker = createPauseTracker();
  tracker.sample(Number.NaN, 50); tracker.sample(0.1, 0); tracker.sample(-1, 50);
  assert.deepEqual(tracker.result(), { durationMs: 0, speakingMs: 0, pauses: 0, longestPauseMs: 0 });
  assert.equal(rms(new Float32Array([0.5, -0.5])), 0.5);
  assert.equal(rms(new Float32Array([])), 0);
});
