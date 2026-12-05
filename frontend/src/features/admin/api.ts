import { apiClient, ApiError, record } from '../../shared/api/client';

export const adminRequest = (path: string, method = 'GET', body?: unknown) => apiClient.request(`/admin${path}`, {
  method, body, authenticated: true, gateway: true, retry: method === 'GET',
});
export function string(value: unknown): string {
  if (typeof value !== 'string') throw new ApiError('Dữ liệu quản trị không hợp lệ.');
  return value;
}
function integer(value: unknown): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new ApiError('Phiên bản quản trị không hợp lệ.');
  return value;
}
function boolean(value: unknown): boolean {
  if (typeof value !== 'boolean') throw new ApiError('Trạng thái quản trị không hợp lệ.');
  return value;
}
export async function access() {
  const r = record(await adminRequest('/access'));
  if (r.role !== 'admin' && r.role !== 'user') throw new ApiError('Quyền quản trị không hợp lệ.');
  return { role: r.role, blocked: boolean(r.blocked) };
}
export type UserRow = { id: string; email: string; fullName: string; role: 'user' | 'admin'; blocked: boolean; version: number };
export type Skill = { id: string; name: string; category: string; description: string; version: number; disabled: boolean };
export type Criterion = { description: string; skillId?: string; relationType: 'ESSENTIAL' | 'OPTIONAL' };
export type Payload = { careerId: string; title: string; sourceKind: 'catalog' | 'sample_jd'; language: 'vi' | 'en'; sourceUri: string;
  collectedAt: string; level: 'intern' | 'fresher' | 'reference'; requirements: Criterion[] };
export type Catalog = { id: string; version: number; editVersion: number; status: 'draft' | 'approved' | 'published' | 'withdrawn'; payload: Payload; criteria: string[] };
export type Page<T> = { items: T[]; total: number; page: number; limit: number };
function parsePage<T>(value: unknown, parse: (value: unknown) => T): Page<T> {
  const r = record(value);
  if (!Array.isArray(r.items)) throw new ApiError('Danh sách quản trị không hợp lệ.');
  return { items: r.items.map(parse), total: integer(r.total), page: integer(r.page), limit: integer(r.limit) };
}
function user(value: unknown): UserRow {
  const r = record(value);
  if (r.role !== 'admin' && r.role !== 'user') throw new ApiError('Vai trò không hợp lệ.');
  return { id: string(r.id), email: string(r.email ?? ''), fullName: string(r.fullName), role: r.role, blocked: boolean(r.blocked), version: integer(r.version) };
}
function skill(value: unknown): Skill {
  const r = record(value);
  return { id: string(r.id), name: string(r.name), category: string(r.category ?? ''), description: string(r.description ?? ''), version: integer(r.version), disabled: boolean(r.disabled) };
}
function catalog(value: unknown): Catalog {
  const r = record(value), p = record(r.payload), data = record(r.data);
  if (!Array.isArray(data.requirements)) throw new ApiError('Tiêu chí nguồn không hợp lệ.');
  if (!['draft','approved','published','withdrawn'].includes(string(r.status)) || !Array.isArray(p.requirements)
    || (p.sourceKind !== 'catalog' && p.sourceKind !== 'sample_jd') || (p.language !== 'vi' && p.language !== 'en')
    || (p.level !== 'intern' && p.level !== 'fresher' && p.level !== 'reference')) throw new ApiError('Nguồn quản trị không hợp lệ.');
  const status = r.status;
  if (status !== 'draft' && status !== 'approved' && status !== 'published' && status !== 'withdrawn') throw new ApiError('Trạng thái không hợp lệ.');
  return { id: string(r.id), version: integer(r.version), editVersion: integer(r.edit_version), status,
    criteria: data.requirements.map(value => string(record(value).description)),
    payload: { careerId: string(p.careerId), title: string(p.title), sourceKind: p.sourceKind, language: p.language,
      sourceUri: string(p.sourceUri), collectedAt: string(p.collectedAt), level: p.level,
      requirements: p.requirements.map(value => { const c = record(value); return { description: string(c.description),
        ...(typeof c.skillId === 'string' ? { skillId: c.skillId } : {}), relationType: c.relationType === 'ESSENTIAL' ? 'ESSENTIAL' : 'OPTIONAL' }; }) } };
}
export const users = async (q: string, page: number) => parsePage(await adminRequest(`/users?q=${encodeURIComponent(q)}&page=${page}`), user);
export const skills = async (q: string, page: number) => parsePage(await adminRequest(`/skills?q=${encodeURIComponent(q)}&page=${page}`), skill);
export const catalogs = async (q: string, page: number, kind: string) => parsePage(await adminRequest(`/catalog?q=${encodeURIComponent(q)}&page=${page}&kind=${kind}`), catalog);
export type Audit = { id: string; actor: string; action: string; target: string; createdAt: string; changes: Record<string, unknown> };
export async function audit(owner: 'user' | 'matcher', before?: string) {
  const r = record(await adminRequest(`/${owner}/audit${before ? `?before=${encodeURIComponent(before)}` : ''}`));
  if (!Array.isArray(r.items)) throw new ApiError('Nhật ký không hợp lệ.');
  return { items: r.items.map(value => { const a = record(value); return { id: string(a.id), actor: string(a.actor_id), action: string(a.action),
    target: string(a.target_id), createdAt: string(a.created_at), changes: record(a.changes) }; }), nextCursor: r.nextCursor == null ? null : string(r.nextCursor) };
}
export type Stats = { service: string; available: boolean; counts: Record<string, unknown> | null };
export async function overview(): Promise<Stats[]> {
  const health = record(await adminRequest('/overview'));
  if (!Array.isArray(health.services)) throw new ApiError('Trạng thái dịch vụ không hợp lệ.');
  return Promise.all(health.services.map(async value => {
    const s = record(value), service = string(s.service), available = boolean(s.available);
    if (!['user','parser','workflow','matcher','advisor'].includes(service)) throw new ApiError('Dịch vụ không hợp lệ.');
    try { return { service, available, counts: record(await adminRequest(`/${service}/stats`)) }; }
    catch (error) { if (error instanceof ApiError && error.status === 403) throw error; return { service, available, counts: null }; }
  }));
}
