import { apiClient, ApiError, record } from '../../shared/api/client';

export type HistoryTab = 'documents' | 'matches';
export type HistoryItem = { id: string; filename: string; createdAt: string; state: string; documentType?: 'cv' | 'jd';
  jobId?: string; taskId?: string; target?: string; mode?: string; score?: number };
export type HistoryPage = { items: HistoryItem[]; nextCursor: string | null };
const options = { authenticated: true, gateway: true };
const listCache=new Map<string,HistoryPage>();
let cacheOwner=apiClient.getSession()?.user.id;
apiClient.subscribe(()=>{const owner=apiClient.getSession()?.user.id;if(owner!==cacheOwner){cacheOwner=owner;listCache.clear();}});
if(typeof window!=='undefined')window.addEventListener('cvision:api-mutation',()=>listCache.clear());
function listKey(tab:HistoryTab,filters:{q:string;kind:string;status:string}){
  return `${cacheOwner||'anonymous'}:${tab}:${filters.q.trim()}:${filters.kind}:${filters.status}`;
}
export function cachedHistory(tab:HistoryTab,filters:{q:string;kind:string;status:string}){
  const value=listCache.get(listKey(tab,filters));return value?{items:[...value.items],nextCursor:value.nextCursor}:undefined;
}
export const historyText = (value: unknown): string => {
  if (typeof value !== 'string' || !value || value.length > 100000) throw new ApiError('Dữ liệu lịch sử không hợp lệ.');
  return value;
};
export async function listHistory(tab: HistoryTab, filters: { q: string; kind: string; status: string }, cursor?: string): Promise<HistoryPage> {
  const query = new URLSearchParams({ limit: '20' });
  if (cursor) query.set('cursor', cursor);
  if (filters.status) query.set('status', filters.status);
  if (filters.kind) query.set(tab === 'documents' ? 'type' : 'mode', filters.kind);
  if (tab === 'documents' && filters.q.trim()) query.set('q', filters.q.trim());
  const data = record(await apiClient.request(`/${tab}?${query}`, options));
  if (!Array.isArray(data.items) || data.items.length > 50 || (data.nextCursor !== null && typeof data.nextCursor !== 'string')) throw new ApiError('Danh sách lịch sử không hợp lệ.');
  const items = data.items.map(value => {
    const r = record(value);
    const stamp = historyText(r.createdAt);
    if (Number.isNaN(Date.parse(stamp)) || !['UPLOADED', 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'].includes(String(r.state))) throw new ApiError('Trạng thái lịch sử không hợp lệ.');
    const item: HistoryItem = { id: historyText(tab === 'documents' ? r.cvId : r.taskId), filename: historyText(r.filename), createdAt: stamp, state: historyText(r.state) };
    if (tab === 'documents') {
      if (r.documentType !== 'cv' && r.documentType !== 'jd') throw new ApiError('Loại tài liệu không hợp lệ.');
      item.documentType = r.documentType;
      if (r.jobId != null) item.jobId = historyText(r.jobId);
      if (r.taskId != null) item.taskId = historyText(r.taskId);
    } else {
      if (!['specific_jd', 'career_reference'].includes(String(r.mode))) throw new ApiError('Chế độ đối chiếu không hợp lệ.');
      item.mode = String(r.mode); item.target = historyText(r.target);
      if (r.score != null) {
        if (typeof r.score !== 'number' || !Number.isFinite(r.score) || r.score < 0 || r.score > 100) throw new ApiError('Điểm không hợp lệ.');
        item.score = r.score;
      }
    }
    return item;
  });
  const page={ items, nextCursor: data.nextCursor as string | null };
  if(!cursor){listCache.set(listKey(tab,filters),page);if(listCache.size>40)listCache.delete(listCache.keys().next().value!);}
  return page;
}
export async function extractionDetail(cvId: string, jobId: string) {
  return record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}/extractions/${encodeURIComponent(jobId)}`, options));
}
export async function deleteHistoryDocument(cvId: string) {
  return record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}`, { ...options, method: 'DELETE' }));
}
export async function revisionDetail(revisionId: string) {
  return record(await apiClient.request(`/documents/revisions/${encodeURIComponent(revisionId)}`, options));
}
export async function matchDetail(taskId: string) {
  return record(await apiClient.request(`/matches/${encodeURIComponent(taskId)}/history`, options));
}
export async function extractionList(cvId: string, cursor?: string) {
  const query = new URLSearchParams({ limit: '20' });
  if (cursor) query.set('cursor', cursor);
  const data = record(await apiClient.request(`/documents/${encodeURIComponent(cvId)}/extractions?${query}`, options));
  if (!Array.isArray(data.items) || data.items.length > 50 || (data.nextCursor !== null && typeof data.nextCursor !== 'string')) throw new ApiError('Lịch sử trích xuất không hợp lệ.');
  return { items: data.items.map(value => { const row = record(value); return { jobId: historyText(row.jobId), taskId: historyText(row.taskId),
    state: historyText(row.state), createdAt: historyText(row.createdAt), attempt: typeof row.attempt === 'number' ? row.attempt : 0 }; }), nextCursor: data.nextCursor as string | null };
}
