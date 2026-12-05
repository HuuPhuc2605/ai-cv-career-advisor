import { apiClient, ApiError, record } from '../../shared/api/client';

export type ChatContext = { kind: 'general' | 'cv' | 'matching' | 'github'; cvRevisionId?: string; taskId?: string; githubJobId?:string };
export type ChatSession = { id: string; title: string; context: ChatContext; created_at: string };
export type ChatReply = { blocks: { kind: string; text: string; citations: string[] }[];
  sources: Record<string, { kind: string; text: string }>; superseded: boolean };
export type ChatTurn = { id: number; request_id: string; question: string; language: 'vi' | 'en';
  state: 'RUNNING' | 'FAILED' | 'COMPLETED'; reply: ChatReply | null; error_code: string | null };
export type ContextOption = { id: string; label: string; time: string };
const options = { authenticated: true, gateway: true };
function text(value: unknown): string {
  if (typeof value !== 'string' || value.length > 100000) throw new ApiError('Phản hồi tư vấn không hợp lệ.');
  return value;
}
function list(value: unknown): unknown[] {
  if (!Array.isArray(value) || value.length > 50) throw new ApiError('Danh sách tư vấn không hợp lệ.');
  return value;
}
export function parseSession(value: unknown): ChatSession {
  const r = record(value), ctx = record(r.context);
  if (!['general', 'cv', 'matching', 'github'].includes(String(ctx.kind))) throw new ApiError('Ngữ cảnh không hợp lệ.');
  const context: ChatContext = { kind: ctx.kind as ChatContext['kind'] };
  if (ctx.cvRevisionId != null) context.cvRevisionId = text(ctx.cvRevisionId);
  if (ctx.taskId != null) context.taskId = text(ctx.taskId);
  if (ctx.githubJobId != null) context.githubJobId = text(ctx.githubJobId);
  return { id: text(r.id), title: text(r.title), context, created_at: text(r.created_at) };
}
export function parseTurn(value: unknown): ChatTurn {
  const r = record(value);
  if (typeof r.id !== 'number' || !Number.isSafeInteger(r.id)
    || !['RUNNING', 'FAILED', 'COMPLETED'].includes(String(r.state)) || !['vi', 'en'].includes(String(r.language))) throw new ApiError('Lượt chat không hợp lệ.');
  let reply: ChatReply | null = null;
  if (r.reply != null) {
    const response = record(r.reply), rawSources = record(response.sources);
    const sources: ChatReply['sources'] = {};
    for (const [key, value] of Object.entries(rawSources)) {
      const source = record(value); sources[key] = { kind: text(source.kind), text: text(source.text) };
    }
    reply = { blocks: list(response.blocks).map(value => {
      const block = record(value);
      const citations = list(block.citations).map(text);
      if (citations.some(id => !sources[id])) throw new ApiError('Dẫn chứng không hợp lệ.');
      return { kind: text(block.kind), text: text(block.text), citations };
    }), sources, superseded: response.superseded === true };
  }
  if (r.state === 'COMPLETED' && !reply) throw new ApiError('Thiếu phản hồi đã lưu.');
  return { id: r.id, request_id: text(r.request_id), question: text(r.question),
    language: r.language as ChatTurn['language'], state: r.state as ChatTurn['state'], reply,
    error_code: r.error_code == null ? null : text(r.error_code) };
}
export async function listSessions(before?: string) {
  const query = new URLSearchParams({ limit: '20' });
  if (before) query.set('before', before);
  return list(record(await apiClient.request(`/chat/sessions?${query}`, options)).items).map(parseSession);
}
export async function createSession(body: { id: string; title: string; context: ChatContext }) {
  return parseSession(await apiClient.request('/chat/sessions', { ...options, method: 'POST', body }));
}
export async function readSession(id: string, before?: number) {
  const query = new URLSearchParams({ limit: '20' });
  if (before) query.set('before', String(before));
  const r = record(await apiClient.request(`/chat/sessions/${id}?${query}`, options));
  return { session: parseSession(r.session), turns: list(r.turns).map(parseTurn) };
}
export async function deleteSession(id: string) {
  const r = record(await apiClient.request(`/chat/sessions/${id}`, { ...options, method: 'DELETE' }));
  if (r.deleted !== true) throw new ApiError('Chưa xác nhận xóa cuộc chat.');
}
export async function sendMessage(id: string, body: { requestId: string; question: string; language: 'vi' | 'en' }) {
  return parseTurn(await apiClient.request(`/chat/sessions/${id}/messages`, { ...options, method: 'POST', body }));
}
export async function contextOptions(kind: 'cv' | 'matching', before?: ContextOption) {
  const query = new URLSearchParams({ kind });
  if (before) { query.set('before', before.id); query.set('cursorTime', before.time); }
  const r = record(await apiClient.request(`/chat/contexts?${query}`, options));
  return list(r.items).map(value => {
    const item = record(value);
    return { id: text(kind === 'cv' ? item.revisionId : item.taskId), time: text(item.createdAt),
      label: `${text(item.filename)}${kind === 'matching' ? ` · ${text(item.target)}` : ''}${item.superseded ? ' · bản cũ' : ''}` };
  });
}
