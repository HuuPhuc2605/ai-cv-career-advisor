import { apiClient, ApiError, record } from '../../shared/api/client';

const options = { authenticated: true, gateway: true };
const pendingUploads = new Map<string, Promise<string>>();
export async function uploadCv(file: File, uploadId: string): Promise<string> {
  const existing = pendingUploads.get(uploadId);
  if (existing) return existing;
  const request = uploadCvOnce(file, uploadId);
  pendingUploads.set(uploadId, request);
  try { return await request; } finally { if (pendingUploads.get(uploadId) === request) pendingUploads.delete(uploadId); }
}
async function uploadCvOnce(file: File, uploadId: string): Promise<string> {
  const filename = `cv.${file.name.split('.').pop()?.toLowerCase()}`;
  const data = record(await apiClient.request(`/documents?filename=${encodeURIComponent(filename)}`,
    { ...options, method: 'POST', body: file, idempotencyKey: uploadId }));
  if (typeof data.cvId !== 'string') throw new ApiError('Phản hồi upload không hợp lệ.');
  return data.cvId;
}
export async function startWorkflow(cvId: string, requestId: string): Promise<string> {
  const response = record(await apiClient.request('/workflows',
    { ...options, method: 'POST', body: { cvId, requestId } }));
  const data = record(response.data);
  if (typeof data.taskId !== 'string') throw new ApiError('Phản hồi workflow không hợp lệ.');
  return data.taskId;
}
export type WorkflowStatus = { state: string; progress: number | null };
export async function workflowState(taskId: string): Promise<WorkflowStatus> {
  const response = record(await apiClient.request(`/workflows/${encodeURIComponent(taskId)}`, options));
  const data = record(response.data);
  if (typeof data.currentState !== 'string') throw new ApiError('Trạng thái workflow không hợp lệ.');
  const progress = typeof data.progress === 'number' && Number.isFinite(data.progress)
    ? Math.max(0, Math.min(100, Math.round(data.progress))) : null;
  return { state: data.currentState, progress };
}
export type ParsedDocument = { state: string; data: Record<string, unknown> | null; errorCode: string | null; jobId: string | null };
export async function readDocument(cvId: string, taskId: string): Promise<ParsedDocument | null> {
  try {
    const data = record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}?taskId=${encodeURIComponent(taskId)}`, options));
    if (data.taskId !== taskId || typeof data.state !== 'string') throw new ApiError('Kết quả không thuộc phiên xử lý hiện tại.');
    const result = data.result == null ? null : record(data.result);
    return { state: data.state, jobId: typeof data.jobId === 'string' ? data.jobId : null,
      data: result?.extractedData == null ? null : record(result.extractedData),
      errorCode: typeof result?.reason === 'string' ? result.reason : null };
  } catch (error) { if (error instanceof ApiError && error.status === 404) return null; throw error; }
}
