import { apiClient, ApiError, record } from '../../shared/api/client';
import type { DocumentRole } from '../../shared/api/document-types';
import { parseCareers, parseComparison, parseDocument, parseMatch, text } from './contracts';
import type { ComparisonInput, MatchInput, ReviewDocument } from './contracts';
import type { ParsedArtifact } from '../../shared/api/document-types';
const options = { authenticated: true, gateway: true };
const pendingUploads = new Map<string, Promise<string>>();
export async function uploadDocument(file: File, role: DocumentRole, requestId: string) {
  const existing = pendingUploads.get(requestId);
  if (existing) return existing;
  const request = uploadDocumentOnce(file, role, requestId);
  pendingUploads.set(requestId, request);
  try { return await request; } finally { if (pendingUploads.get(requestId) === request) pendingUploads.delete(requestId); }
}
async function uploadDocumentOnce(file: File, role: DocumentRole, requestId: string) {
  const filename = `${role}.${file.name.split('.').pop()?.toLowerCase()}`;
  return text(record(await apiClient.request(`/documents?filename=${encodeURIComponent(filename)}&documentType=${role}`,
    { ...options, method: 'POST', body: file, idempotencyKey: requestId })).cvId);
}
export async function extractDocument(cvId: string, requestId: string) {
  return text(record(record(await apiClient.request('/workflows', { ...options, method: 'POST', body: { cvId, requestId } })).data).taskId);
}
export async function readExtractionWorkflow(taskId: string): Promise<{ state: string; progress: number | null }> {
  const data = record(record(await apiClient.request(`/workflows/${encodeURIComponent(taskId)}`, options)).data);
  const progress = typeof data.progress === 'number' && Number.isFinite(data.progress)
    ? Math.max(0, Math.min(100, Math.round(data.progress))) : null;
  return { state: text(data.currentState), progress };
}
export async function readExtraction(cvId: string, taskId: string, role: DocumentRole) {
  try {
    const data = record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}?taskId=${encodeURIComponent(taskId)}`, options));
    if (data.taskId !== taskId || !['PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'].includes(String(data.state))) throw new ApiError('Kết quả không thuộc lượt trích xuất hiện tại.');
    const result = data.result == null ? null : record(data.result);
    return { state: text(data.state), jobId: data.state === 'COMPLETED' ? text(data.jobId) : null,
      data: data.state === 'COMPLETED' && result ? parseDocument(result.extractedData, role) : null,
      errorCode: typeof result?.reason === 'string' ? result.reason : null };
  } catch (error) { if (error instanceof ApiError && error.status === 404) return null; throw error; }
}
export async function saveRevision(cvId: string, parentId: string, data: ReviewDocument, requestId: string) {
  return text(record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}/revisions`,
    { ...options, method: 'POST', body: { parentId, data, requestId } })).revisionId);
}
export async function confirmRevision(id: string) {
  const data = record(await apiClient.request(`/documents/revisions/${encodeURIComponent(id)}/confirm`, { ...options, method: 'POST' }));
  if (data.revisionId !== id || data.confirmed !== true) throw new ApiError('Máy chủ chưa xác nhận bản kiểm tra.');
}
export async function careers() { return parseCareers(await apiClient.request('/careers', options)); }
export type SavedCv = { cvId: string; filename: string; createdAt: string; state: string; jobId: string | null };

export async function savedCvs(): Promise<SavedCv[]> {
  const data = record(await apiClient.request('/documents?type=cv&limit=20', options));
  if (!Array.isArray(data.items)) throw new ApiError('Danh sách CV đã lưu không hợp lệ.');
  return data.items.map(item => {
    const row = record(item);
    if (typeof row.cvId !== 'string' || typeof row.filename !== 'string' || typeof row.createdAt !== 'string'
      || typeof row.state !== 'string' || (row.jobId != null && typeof row.jobId !== 'string')) {
      throw new ApiError('Thông tin CV đã lưu không hợp lệ.');
    }
    return { cvId: row.cvId, filename: row.filename, createdAt: row.createdAt, state: row.state, jobId: row.jobId == null ? null : row.jobId };
  });
}

export async function loadSavedCv(item: SavedCv): Promise<ParsedArtifact> {
  if (!item.jobId || item.state !== 'COMPLETED') throw new ApiError('CV này chưa có kết quả trích xuất hoàn tất.');
  const extraction = record(await apiClient.request(`/documents/${encodeURIComponent(item.cvId)}/extractions/${encodeURIComponent(item.jobId)}`, options));
  if (extraction.cvId !== item.cvId || extraction.jobId !== item.jobId || extraction.state !== 'COMPLETED') {
    throw new ApiError('Kết quả trích xuất CV không còn khả dụng.');
  }
  const result = record(extraction.result);
  parseDocument(result.extractedData, 'cv');
  if (typeof extraction.latestRevisionId !== 'string' || !extraction.latestRevisionId) {
    throw new ApiError('CV đã lưu chưa có bản xác nhận để đối chiếu.');
  }
  const revision = record(await apiClient.request(`/documents/revisions/${encodeURIComponent(extraction.latestRevisionId)}`, options));
  if (revision.cvId !== item.cvId || revision.revisionId !== extraction.latestRevisionId || revision.confirmed !== true
    || typeof revision.superseded !== 'boolean' || revision.superseded) {
    throw new ApiError('CV đã lưu chưa có bản xác nhận còn hiệu lực.');
  }
  const revisionData = parseDocument(revision.data, 'cv');
  return { cvId: item.cvId, jobId: item.jobId, taskId: typeof extraction.taskId === 'string' ? extraction.taskId : '',
    filename: item.filename, data: revisionData, revisionId: extraction.latestRevisionId, confirmed: true, superseded: false };
}

export async function startMatching(input: MatchInput, requestId: string) {
  return text(record(record(await apiClient.request('/workflows/matches', { ...options, method: 'POST', body: { ...input, requestId } })).data).taskId);
}
export async function readMatching(taskId: string, input: MatchInput, cv: ReviewDocument) {
  return parseMatch(await apiClient.request(`/matches/${encodeURIComponent(taskId)}`, options), taskId, input, cv);
}
export async function startComparison(input: ComparisonInput, requestId: string) {
  return text(record(record(await apiClient.request('/workflows/comparisons', {
    ...options, method: 'POST', body: { ...input, requestId },
  })).data).comparisonId);
}
export async function readComparison(comparisonId: string, cv: ReviewDocument, cvRevisionId: string) {
  return parseComparison(await apiClient.request(`/comparisons/${encodeURIComponent(comparisonId)}`, options), cv, cvRevisionId);
}
