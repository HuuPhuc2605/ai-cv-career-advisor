import { apiClient, ApiError, record } from '../../shared/api/client';

export type Callback = { code: string; state: string };
export type Repo = { repositoryId: number; name: string; private: boolean; state: string; sha?: string;
  error?: string; findings?: Finding[]; scope?: { files: number; limited: boolean } };
export type Finding = { id: string; skill: string; level: string; path: string; coverage: string };
export type Job = { id: string; state: string; usable: boolean; repos: Repo[]; segments: { id: string; text: string }[];
  omittedSegments: number; chatCount: number; result: { blocks: { text: string; citations: string[] }[] } | null };
export type JobStatus = {id:string;state:string;usable:boolean;repos:{repositoryId:number;name:string;state:string;sha?:string;error?:string;scope?:{files:number;limited:boolean}}[]};
export type Status = { configured: boolean; connected: boolean; login?: string; installationUrl?: string; chatCount:number };
export type Preview = { hash: string; json: string; payload: { facts: { id: string; skill: string; level: string; role: string }[]; cv: { id: string; text: string }[] } };
const options = { authenticated: true, gateway: true };
export async function call(path: string, method = 'GET', body?: unknown): Promise<unknown> {
  return apiClient.request(`/github${path}`, { ...options, method, body });
}
function text(v: unknown): string { if (typeof v !== 'string') throw new ApiError('Dữ liệu GitHub không hợp lệ.'); return v; }
function number(v: unknown): number { if (typeof v !== 'number' || !Number.isSafeInteger(v)) throw new ApiError('Số không hợp lệ.'); return v; }
function list(v: unknown): unknown[] { if (!Array.isArray(v) || v.length>500) throw new ApiError('Danh sách không hợp lệ.'); return v; }
export function parseRepo(v: unknown): Repo {
  const r = record(v);
  return { repositoryId: number(r.repositoryId), name: text(r.name), private: r.private===true, state: text(r.state),
    sha: r.sha==null ? undefined : text(r.sha), error: r.error==null ? undefined : text(r.error),
    scope: r.scope==null ? undefined : { files: number(record(r.scope).files), limited: record(r.scope).limited===true },
    findings: r.findings==null ? undefined : list(r.findings).map(v => { const f=record(v); return { id:text(f.id), skill:text(f.skill), level:text(f.level), path:text(f.path), coverage:text(f.coverage) }; }) };
}
export async function getStatus(): Promise<Status> {
  const r=record(await call('/status'));
  if (typeof r.configured!=='boolean' || typeof r.connected!=='boolean') throw new ApiError('Trạng thái không hợp lệ.');
  return { configured:r.configured, connected:r.connected, chatCount:r.chatCount==null?0:number(r.chatCount), login:r.login==null ? undefined : text(r.login),
    installationUrl:r.installationUrl==null ? undefined : text(r.installationUrl) };
}
export async function getRepos(cursor?:string) {
  const query=cursor ? `?cursor=${encodeURIComponent(cursor)}` : '';
  const r=record(await call(`/repositories${query}`));
  return { items:list(r.items).map(parseRepo), limited:r.limited===true,
    nextCursor:r.nextCursor==null?undefined:text(r.nextCursor) };
}
export async function getJobs() { return list(record(await call('/jobs')).items).map(v => { const r=record(v); return { id:text(r.id), state:text(r.state) }; }); }
export async function getCvs(before?:string) {
  const page=record(await apiClient.request(`/chat/contexts?kind=cv${before?`&before=${encodeURIComponent(before)}`:''}`,options));
  const items=list(page.items).map(v=>{const c=record(v); return {id:text(c.revisionId),label:text(c.filename)};});
  return {items,nextCursor:items.length===20?items.at(-1)?.id:undefined,limited:false};
}
export async function getJob(id: string): Promise<Job> {
  const r=record(await call(`/jobs/${id}`));
  return { id:text(r.id), state:text(r.state), usable:r.usable===true, repos:list(r.repos).map(parseRepo), chatCount:number(r.chatCount), omittedSegments:number(r.omittedSegments),
    segments:list(r.segments).map(v=>{const s=record(v); return {id:text(s.id),text:text(s.text)};}),
    result:r.result==null ? null : { blocks:list(record(r.result).blocks).map(v=>{const b=record(v);return {text:text(b.text),citations:list(b.citations).map(text)};}) } };
}
export async function getJobStatus(id:string):Promise<JobStatus>{
  const r=record(await call(`/jobs/${id}/status`));
  return {id:text(r.id),state:text(r.state),usable:r.usable===true,repos:list(r.repos).map(v=>{
    const repo=record(v),scope=repo.scope==null?undefined:record(repo.scope);
    return {repositoryId:number(repo.repositoryId),name:text(repo.name),state:text(repo.state),
      sha:repo.sha==null?undefined:text(repo.sha),error:repo.error==null?undefined:text(repo.error),
      scope:scope?{files:number(scope.files),limited:scope.limited===true}:undefined};
  })};
}
export async function getPreview(id: string, selections: {id:string;role:string}[], segmentIds:string[]): Promise<Preview> {
  const r=record(await call(`/jobs/${id}/preview`, 'POST', {selections,segmentIds})), p=record(r.payload);
  return { hash:text(r.hash), json:text(r.json), payload:{ facts:list(p.facts).map(v=>{const f=record(v);return {id:text(f.id),skill:text(f.skill),level:text(f.level),role:text(f.role)};}),
    cv:list(p.cv).map(v=>{const s=record(v);return {id:text(s.id),text:text(s.text)};}) } };
}
export async function startLink() {
  const url = new URL(text(record(await call('/link','POST')).url));
  if (url.origin!=='https://github.com' || url.pathname!=='/login/oauth/authorize') throw new ApiError('Địa chỉ liên kết không hợp lệ.');
  window.location.assign(url.href);
}
export function errorMessage(error: unknown) {
  const messages: Record<string,string> = { APP_NOT_CONFIGURED:'Máy chủ chưa cấu hình GitHub App. Xem hướng dẫn thiết lập trong tài liệu service 6.',
    RELINK_REQUIRED:'Liên kết hết hạn hoặc bị thu hồi. Hãy liên kết lại GitHub.', PERMISSION_REQUIRED:'Chưa có quyền đọc repo. Kiểm tra repo đã cấp cho App và phê duyệt của tổ chức, rồi tải lại.',
    QUOTA:'GitHub đã hết hạn mức API. Chờ hạn mức được khôi phục rồi thử lại repo lỗi.', READ_LIMIT:'Đã chạm giới hạn đọc hoặc thời gian. Kết quả chỉ phản ánh phần đã đọc.', INVALID_CURSOR:'Trang repo đã hết hạn. Hãy tải lại danh sách repo.',
    GITHUB_UNAVAILABLE:'GitHub tạm thời không phản hồi. Hãy thử lại.', EMPTY_REPOSITORY:'Repo chưa có commit để đọc.' };
  const text=error instanceof Error ? error.message : String(error);
  return messages[text] || text;
}
