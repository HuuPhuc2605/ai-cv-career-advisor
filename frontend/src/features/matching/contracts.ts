import { ApiError, record } from '../../shared/api/client.ts';
import type { DocumentRole } from '../../shared/api/document-types';

export type Source = { sourceId: string; text: string; [key: string]: unknown };
export type Citation = { sourceId: string; quote: string };
export type Requirement = { description: string; evidence: Citation[] };
export type StructuredRow = Record<string, unknown>;
export type ReviewDocument = {
  documentType: DocumentRole; skills: string[]; education: StructuredRow[];
  experience: StructuredRow[]; projects: StructuredRow[]; sourceSegments: Source[];
  requirements: Requirement[]; language: string; responsibilities: string[];
  evidence: Citation[]; warnings: string[]; schemaVersion: string;
};
export type Career = { referenceId: string; careerId: string; title: string; version: number;
  language: string; sourceKind: 'catalog' | 'sample_jd'; sourceUri: string; collectedAt: string };
export type Outcome = 'met' | 'partial' | 'not_evidenced';
export type RequirementResult = Requirement & { id: string; category: string; mandatory: boolean;
  outcome: Outcome; points: number; reason: string; jdEvidence: Citation[]; verificationStatus?: 'verified' | 'unverified' | 'unsupported' };
export type MatchResult = { score: number; requirements: RequirementResult[]; mandatoryGaps: string[];
  categoryScores: Record<string, number>; warnings: string[]; scoreVersion: string };
export type MatchInput = { cvRevisionId: string; jdRevisionId?: string; referenceId?: string };
export type MatchResponse = { taskId: string; state: string; superseded: boolean; result: MatchResult | null;
  errorCode: string | null; mode: 'specific_jd' | 'career_reference' };
export type ComparisonInput = { cvRevisionId: string; jdRevisionIds?: string[]; referenceId?: string; allCareers?: boolean };
export type ComparisonItem = { itemId: string; taskId: string; selectionOrder: number; targetType: 'jd' | 'career';
  jdRevisionId: string | null; referenceId: string | null; target: string; state: string; score: number | null;
  result: MatchResult | null; errorCode: string | null };
export type ComparisonResponse = { comparisonId: string; cvRevisionId: string;
  mode: 'specific_jd' | 'career_reference' | 'all_careers'; state: 'RUNNING' | 'COMPLETED' | 'FAILED'; partial: boolean;
  candidateTotal: number; selectedTotal: number; completedCount: number; failedCount: number; items: ComparisonItem[] };

function invalid(): never { throw new ApiError('Dữ liệu máy chủ không hợp lệ. Hãy kiểm tra lại kết quả.'); }
export function text(value: unknown): string { return typeof value === 'string' && value.length > 0 && value.length <= 100000 ? value : invalid(); }
export function strings(value: unknown): string[] { return Array.isArray(value) && value.length <= 1000 ? value.map(text) : invalid(); }
function number(value: unknown, max = 100): number { return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= max ? value : invalid(); }
function citations(value: unknown): Citation[] {
  if (!Array.isArray(value) || value.length > 100) return invalid();
  return value.map(item => { const r = record(item); return { sourceId: text(r.sourceId), quote: text(r.quote) }; });
}
export function parseDocument(value: unknown, role: DocumentRole): ReviewDocument {
  const r = record(value);
  if (r.documentType !== role || !Array.isArray(r.sourceSegments) || !r.sourceSegments.length || r.sourceSegments.length > 100) return invalid();
  // DOCX paragraphs/pages may be empty. Preserve their IDs and original text
  // for revision provenance; only citation quotes must be nonempty.
  const sourceSegments = r.sourceSegments.map(item => {
    const s = record(item);
    if (typeof s.text !== 'string') return invalid();
    return { ...s, sourceId: text(s.sourceId), text: s.text };
  });
  if (sourceSegments.some(s => s.sourceId.length > 200 || s.text.length > 30000)) return invalid();
  if (new Set(sourceSegments.map(s => s.sourceId)).size !== sourceSegments.length || sourceSegments.reduce((n, s) => n + s.text.length, 0) > 100000) return invalid();
  const rows = (value: unknown) => value === undefined ? [] : Array.isArray(value) && value.length <= 300 ? value.map(record) : invalid();
  const requirements = (r.requirements === undefined ? [] : rows(r.requirements)).map(item => ({ description: text(item.description), evidence: citations(item.evidence) }));
  for (const requirement of requirements) {
    if (!requirement.evidence.length || requirement.evidence.some(e => !sourceSegments.some(s => s.sourceId === e.sourceId && s.text.includes(e.quote)))) return invalid();
  }
  return { documentType: role, skills: strings(r.skills), education: rows(r.education), experience: rows(r.experience), projects: rows(r.projects), sourceSegments, requirements,
    language: typeof r.language === 'string' ? r.language : 'unknown', responsibilities: r.responsibilities === undefined ? [] : strings(r.responsibilities),
    evidence: r.evidence === undefined ? [] : citations(r.evidence), warnings: r.warnings === undefined ? [] : strings(r.warnings), schemaVersion: typeof r.schemaVersion === 'string' ? r.schemaVersion : '2.0' };
}
export function parseCareers(value: unknown): Career[] {
  if (!Array.isArray(value) || value.length > 1000) return invalid();
  return value.map(item => {
    const r = record(item);
    if ((r.sourceKind !== 'catalog' && r.sourceKind !== 'sample_jd') || !Number.isSafeInteger(r.version) || Number(r.version) < 1) return invalid();
    return { referenceId: text(r.referenceId), careerId: text(r.careerId), title: text(r.title), version: Number(r.version), language: text(r.language),
      sourceKind: r.sourceKind, sourceUri: text(r.sourceUri), collectedAt: text(r.collectedAt) };
  });
}
export function parseMatchResult(value: unknown, cv: ReviewDocument): MatchResult {
  const data = record(value);
  if (!Array.isArray(data.requirements) || !data.requirements.length || data.requirements.length > 300) return invalid();
  const requirements = data.requirements.map(item => {
    const q = record(item);
    if (!['met', 'partial', 'not_evidenced'].includes(String(q.outcome)) || typeof q.mandatory !== 'boolean') return invalid();
    const evidence = citations(q.evidence);
    if (q.verificationStatus != null && !['verified', 'unverified', 'unsupported'].includes(String(q.verificationStatus))) return invalid();
    if (evidence.some(e => !cv.sourceSegments.some(s => s.sourceId === e.sourceId && s.text.includes(e.quote)))) return invalid();
    return { id: text(q.id), description: text(q.description), category: text(q.category), mandatory: q.mandatory,
      outcome: q.outcome as Outcome, points: number(q.points, 1), reason: text(q.reason), evidence, jdEvidence: citations(q.jdEvidence),
      ...(q.verificationStatus != null ? { verificationStatus: q.verificationStatus as 'verified' | 'unverified' | 'unsupported' } : {}) };
  });
  if (new Set(requirements.map(q => q.id)).size !== requirements.length) return invalid();
  const categories = record(data.categoryScores);
  return { score: number(data.score), requirements, mandatoryGaps: strings(data.mandatoryGaps),
    categoryScores: Object.fromEntries(Object.entries(categories).map(([k, v]) => [k, number(v)])), warnings: strings(data.warnings), scoreVersion: text(data.scoreVersion) };
}

export function parseMatch(value: unknown, taskId: string, input: MatchInput, cv: ReviewDocument): MatchResponse {
  const r = record(value);
  const mode = input.jdRevisionId ? 'specific_jd' : 'career_reference';
  if (r.taskId !== taskId || r.cvRevisionId !== input.cvRevisionId || r.mode !== mode || typeof r.superseded !== 'boolean'
    || (input.jdRevisionId ? r.jdRevisionId !== input.jdRevisionId : r.referenceId !== input.referenceId)
    || !['PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'].includes(String(r.state))) return invalid();
  let result: MatchResult | null = null;
  if (r.result != null) {
    result = parseMatchResult(r.result, cv);
  }
  return { taskId, state: text(r.state), mode, superseded: r.superseded, result, errorCode: r.errorCode == null ? null : text(r.errorCode) };
}

export function parseComparison(value: unknown, cv: ReviewDocument, expectedCvRevisionId?: string): ComparisonResponse {
  const r = record(value);
  if (!['specific_jd', 'career_reference', 'all_careers'].includes(String(r.mode))
    || !['RUNNING', 'COMPLETED', 'FAILED'].includes(String(r.state)) || typeof r.partial !== 'boolean'
    || r.cvRevisionId == null || (expectedCvRevisionId != null && r.cvRevisionId !== expectedCvRevisionId)
    || !Array.isArray(r.items) || r.items.length < 1 || r.items.length > 20) return invalid();
  const items = r.items.map(item => {
    const q = record(item);
    if (!['jd', 'career'].includes(String(q.targetType)) || !Number.isSafeInteger(q.selectionOrder)
      || !['PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'].includes(String(q.state))) return invalid();
    const score = q.score == null ? null : number(q.score);
    return { itemId: text(q.itemId), taskId: text(q.taskId), selectionOrder: q.selectionOrder as number,
      targetType: q.targetType as 'jd' | 'career', jdRevisionId: q.jdRevisionId == null ? null : text(q.jdRevisionId),
      referenceId: q.referenceId == null ? null : text(q.referenceId), target: text(q.target), state: text(q.state), score,
      result: q.result == null ? null : parseMatchResult(q.result, cv), errorCode: q.errorCode == null ? null : text(q.errorCode) };
  });
  if (new Set(items.map(item => item.itemId)).size !== items.length || items.some(item => item.result && item.state !== 'COMPLETED')) return invalid();
  return { comparisonId: text(r.comparisonId), cvRevisionId: text(r.cvRevisionId), mode: r.mode as ComparisonResponse['mode'],
    state: r.state as ComparisonResponse['state'], partial: r.partial, candidateTotal: number(r.candidateTotal, 10000),
    selectedTotal: number(r.selectedTotal, 20), completedCount: number(r.completedCount, 20), failedCount: number(r.failedCount, 20), items };
}

export function reviewError(doc: ReviewDocument): string | null {
  if (!doc.sourceSegments.some(s => s.text.trim())) return 'Tài liệu chưa có nội dung để đối chiếu.';
  if (doc.skills.length > 300 || doc.skills.some(s => !s.trim() || s.length > 200)) return 'Mỗi kỹ năng tối đa 200 ký tự; tối đa 300 kỹ năng.';
  if (doc.documentType === 'jd' && !doc.requirements.length) return 'Thêm ít nhất một yêu cầu có dẫn chứng từ JD.';
  if (doc.requirements.length > 100 || doc.requirements.some(q => !q.description.trim() || q.description.length > 3000 || !q.evidence.length
    || q.evidence.some(e => !e.quote || e.quote.length > 3000 || !doc.sourceSegments.some(s => s.sourceId === e.sourceId && s.text.includes(e.quote))))) return 'Mỗi yêu cầu cần nội dung và trích dẫn hợp lệ từ JD (tối đa 3000 ký tự).';
  return null;
}
