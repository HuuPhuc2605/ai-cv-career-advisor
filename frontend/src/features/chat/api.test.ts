import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseSession, parseTurn } from './api.ts';

const turn = (reply: unknown) => ({ id: 1, request_id: 'r1', question: 'Q', language: 'vi', state: 'COMPLETED', error_code: null, reply });

test('reads an agent session with its allowlisted sources', () => {
  const session = parseSession({ id: 's', title: 'Agent', created_at: '2026-12-07T00:00:00Z',
    context: { kind: 'agent', consentVersion: 1, sources: { cvRevisionIds: ['rev'], taskIds: [], githubJobIds: ['job'] } } });
  assert.deepEqual(session.context, { kind: 'agent', sources: { cvRevisionIds: ['rev'], taskIds: [], githubJobIds: ['job'] } });
});

test('keeps agent steps and accepts GitHub citations returned by tools', () => {
  const parsed = parseTurn(turn({ superseded: false,
    sources: { 'gh:gh1:8:resources': { kind: 'github', text: 'Repository org/shop functional areas: Booking' } },
    blocks: [{ kind: 'advice', text: 'Repo shop có module Booking.', citations: ['gh:gh1:8:resources'] }],
    steps: [{ tool: 'get_project_evidence', source: 'gh1', ok: true, sources: 1, label: 'org/shop' },
      { tool: 'get_cv', source: 'cv9', ok: false, sources: 0 }] }));
  assert.deepEqual(parsed.reply?.steps, [{ tool: 'get_project_evidence', source: 'gh1', ok: true, sources: 1, label: 'org/shop' },
    { tool: 'get_cv', source: 'cv9', ok: false, sources: 0 }]);
});

test('classic replies have no steps; malformed steps and unknown citations are rejected', () => {
  assert.deepEqual(parseTurn(turn({ superseded: false, sources: {}, blocks: [] })).reply?.steps, []);
  assert.throws(() => parseTurn(turn({ superseded: false, sources: {}, blocks: [], steps: [{ tool: 'get_cv', source: 'cv1', ok: 'yes', sources: 1 }] })));
  assert.throws(() => parseTurn(turn({ superseded: false, sources: {}, blocks: [{ kind: 'advice', text: 'x', citations: ['gh:gh1:9:project'] }] })));
});

test('reads interview sessions and per-turn interview state', () => {
  const session = parseSession({ id: 's', title: 'PV', created_at: '2026-12-10T00:00:00Z',
    context: { kind: 'agent', consentVersion: 1, interview: { questionCount: 5 }, sources: { cvRevisionIds: ['rev'], taskIds: [], githubJobIds: [] } } });
  assert.deepEqual(session.context.interview, { questionCount: 5 });
  const parsed = parseTurn(turn({ superseded: false, sources: {}, steps: [],
    blocks: [{ kind: 'advice', text: 'Tốt.', citations: [] }, { kind: 'question', text: 'Redis TTL là gì?', citations: [] }],
    interview: { step: 'evaluate_and_ask', total: 5, final: false, questionNumber: 2, answeredQuestion: 1, score: 4, focus: 'applied' } }));
  assert.equal(parsed.reply?.interview?.score, 4);
  assert.equal(parsed.reply?.interview?.focus, 'applied');
  assert.equal(parseTurn(turn({ superseded: false, sources: {}, blocks: [],
    interview: { step: 'ask', total: 5, final: false, questionNumber: 1, answeredQuestion: null, score: null } })).reply?.interview?.focus, null);
  assert.equal(parsed.reply?.interview?.questionNumber, 2);
  assert.equal(parseTurn(turn({ superseded: false, sources: {}, blocks: [] })).reply?.interview, null);
  for (const bad of [{ step: 'ask', total: 5, final: false, questionNumber: 6, answeredQuestion: null, score: null },
    { step: 'ask', total: 5, final: false, questionNumber: 1, answeredQuestion: null, score: 7 },
    { step: 'skip', total: 5, final: false, questionNumber: 1, answeredQuestion: null, score: null }])
    assert.throws(() => parseTurn(turn({ superseded: false, sources: {}, blocks: [], interview: bad })));
});
