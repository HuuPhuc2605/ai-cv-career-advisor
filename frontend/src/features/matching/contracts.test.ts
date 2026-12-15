import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseComparison, parseDocument, parseMatch, reviewError } from './contracts.ts';

const cv = parseDocument({ documentType: 'cv', skills: ['Python'], sourceSegments: [{ sourceId: 'c1', text: 'Built Python APIs.' }], education: [], experience: [] }, 'cv');
const input = { cvRevisionId: 'rev', referenceId: 'ref' };
const payload = () => ({ taskId: 'task', mode: 'career_reference', cvRevisionId: 'rev', referenceId: 'ref', superseded: false, state: 'COMPLETED', errorCode: null,
  result: { score: 100, scoreVersion: 'evidence-v1.1', categoryScores: { skills: 100 }, mandatoryGaps: [], warnings: [], requirements: [{ id: 'r1', description: 'Python',
    category: 'skills', mandatory: true, outcome: 'met', points: 1, reason: 'Explicit evidence', evidence: [{ sourceId: 'c1', quote: 'Built Python APIs.' }], jdEvidence: [{ sourceId: 'j1', quote: 'Python' }] }] } });
test('result validation rejects another revision, task, missing evidence and invalid score', () => {
  assert.equal(parseMatch(payload(), 'task', input, cv).result?.score, 100);
  for (const changed of [{ ...payload(), taskId: 'other' }, { ...payload(), cvRevisionId: 'other' }, { ...payload(), mode: 'specific_jd' }]) assert.throws(() => parseMatch(changed, 'task', input, cv));
  const wrongQuote = payload(); wrongQuote.result.requirements[0].evidence[0].quote = 'Invented project';
  assert.throws(() => parseMatch(wrongQuote, 'task', input, cv));
  const invalidScore = payload(); invalidScore.result.score = NaN;
  assert.throws(() => parseMatch(invalidScore, 'task', input, cv));
});
test('JD review needs original-source citations and cannot silently become a CV', () => {
  assert.throws(() => parseDocument({ ...cv, documentType: 'cv' }, 'jd'));
  const jd = parseDocument({ documentType: 'jd', skills: [], sourceSegments: [{ sourceId: 'j1', text: 'Python required.' }], requirements: [] }, 'jd');
  assert.match(reviewError(jd) || '', /ít nhất một yêu cầu/);
  jd.requirements = [{ description: 'Python', evidence: [{ sourceId: 'j1', quote: 'Invented' }] }];
  assert.ok(reviewError(jd));
});

test('DOCX empty paragraphs retain provenance without rejecting valid JD citations', () => {
  const payload = { documentType: 'jd', skills: ['Python'], sourceSegments: [
    { sourceId: 'blank', text: '' }, { sourceId: 'j1', text: 'Python required.' }, { sourceId: 'spacing', text: '\n' },
  ], requirements: [{ description: 'Python', evidence: [{ sourceId: 'j1', quote: 'Python required.' }] }] };
  const jd = parseDocument(payload, 'jd');
  assert.deepEqual(jd.sourceSegments, payload.sourceSegments);
  assert.equal(reviewError(jd), null);
  assert.throws(() => parseDocument({ ...payload, sourceSegments: [{ sourceId: 'j1', text: null }] }, 'jd'));
  assert.throws(() => parseDocument({ ...payload, requirements: [{ description: 'Python', evidence: [{ sourceId: 'blank', quote: 'Python' }] }] }, 'jd'));
  assert.ok(reviewError(parseDocument({ documentType: 'jd', skills: [], sourceSegments: [{ sourceId: 'blank', text: '' }], requirements: [] }, 'jd')));
});

test('comparison keeps each completed result and validates CV evidence', () => {
  const comparison = {
    comparisonId: 'cmp_1', cvRevisionId: 'rev', mode: 'specific_jd', state: 'COMPLETED', partial: true,
    candidateTotal: 2, selectedTotal: 2, completedCount: 1, failedCount: 1,
    items: [
      { itemId: 'cmp_1_01', taskId: 'cmp_1_01', selectionOrder: 1, targetType: 'jd', jdRevisionId: 'jd_1', referenceId: null,
        target: 'JD one.pdf', state: 'COMPLETED', score: 87, result: payload().result, errorCode: null },
      { itemId: 'cmp_1_02', taskId: 'cmp_1_02', selectionOrder: 2, targetType: 'jd', jdRevisionId: 'jd_2', referenceId: null,
        target: 'JD two.pdf', state: 'FAILED', score: null, result: null, errorCode: 'MATCH_FAILED' },
    ],
  };
  const parsed = parseComparison(comparison, cv, 'rev');
  assert.equal(parsed.items[0].result?.score, 100);
  assert.equal(parsed.items[1].result, null);
  const invalid = structuredClone(comparison);
  invalid.items[0].result.requirements[0].evidence[0].quote = 'Invented project';
  assert.throws(() => parseComparison(invalid, cv));
  assert.throws(() => parseComparison(comparison, cv, 'other'));
});
