import { apiClient, ApiError, record } from './client.ts';

// Advisor API shared by the chat (Tư vấn AI) and interview practice features.

export type AgentSources = { cvRevisionIds: string[]; taskIds: string[]; githubJobIds: string[] };
export type ChatContext = { kind: 'general' | 'cv' | 'matching' | 'github' | 'agent'; cvRevisionId?: string; taskId?: string; githubJobId?:string;
  sources?: AgentSources; interview?: { questionCount: number } };
export type InterviewState = { step: 'ask' | 'evaluate_and_ask' | 'evaluate_and_finish'; total: number; final: boolean;
  questionNumber: number | null; answeredQuestion: number | null; score: number | null;
  /** 'applied': how the candidate applied a technology in a project; 'concept': a technology question. Absent on older turns. */
  focus: 'applied' | 'concept' | null };
export type AgentStep = { tool: string; source: string; ok: boolean; sources: number; label?: string };
export type ChatSession = { id: string; title: string; context: ChatContext; created_at: string };
export type ChatReply = { blocks: { kind: string; text: string; citations: string[] }[];
  sources: Record<string, { kind: string; text: string }>; superseded: boolean; steps: AgentStep[]; interview: InterviewState | null };
/** Numbers for one spoken answer: words/fillers from the transcript, timing measured by the browser (if any). */
export type VoiceMetrics = { wordCount: number; fillerCount: number; fillers: Record<string, number>; repeatCount: number;
  durationSeconds?: number; speakingSeconds?: number; pauseCount?: number; longestPauseSeconds?: number; wordsPerMinute?: number;
  /** Measured pace against the comfortable range (words per minute); absent on older answers or without timing. */
  pace?: { label: 'slow' | 'good' | 'fast' | 'too_fast'; low: number; high: number } };
/** Gemini's coaching on how the answer was said (not its technical score). */
export type VoiceDelivery = { tone: { label: 'confident' | 'calm' | 'hesitant' | 'rushed' | 'monotone'; reason: string };
  clarity: number; fluency: number; structure: { label: 'direct' | 'star' | 'rambling' | 'unclear'; note: string };
  vaguePhrases: string[]; tips: string[]; rewrite: string | null };
export type VoiceAnswer = { metrics: VoiceMetrics; delivery: VoiceDelivery | null };
export type ChatTurn = { id: number; request_id: string; question: string; language: 'vi' | 'en';
  state: 'RUNNING' | 'FAILED' | 'COMPLETED'; reply: ChatReply | null; error_code: string | null; voice: VoiceAnswer | null };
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
  if (!['general', 'cv', 'matching', 'github', 'agent'].includes(String(ctx.kind))) throw new ApiError('Ngữ cảnh không hợp lệ.');
  const context: ChatContext = { kind: ctx.kind as ChatContext['kind'] };
  if (ctx.cvRevisionId != null) context.cvRevisionId = text(ctx.cvRevisionId);
  if (ctx.taskId != null) context.taskId = text(ctx.taskId);
  if (ctx.githubJobId != null) context.githubJobId = text(ctx.githubJobId);
  if (ctx.kind === 'agent') {
    const src = record(ctx.sources), ids = (value: unknown) => value == null ? [] : list(value).map(text);
    context.sources = { cvRevisionIds: ids(src.cvRevisionIds), taskIds: ids(src.taskIds), githubJobIds: ids(src.githubJobIds) };
    if (ctx.interview != null) context.interview = { questionCount: count(record(ctx.interview).questionCount, 3, 10) };
  }
  return { id: text(r.id), title: text(r.title), context, created_at: text(r.created_at) };
}
function count(value: unknown, min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < min || value > max) throw new ApiError('Số liệu phỏng vấn không hợp lệ.');
  return value;
}
function nullableCount(value: unknown, min: number, max: number): number | null {
  return value == null ? null : count(value, min, max);
}
function parseInterview(value: unknown): InterviewState {
  const r = record(value);
  if (!['ask', 'evaluate_and_ask', 'evaluate_and_finish'].includes(String(r.step)) || typeof r.final !== 'boolean') throw new ApiError('Trạng thái phỏng vấn không hợp lệ.');
  const total = count(r.total, 3, 10);
  return { step: r.step as InterviewState['step'], total, final: r.final, questionNumber: nullableCount(r.questionNumber, 1, total),
    answeredQuestion: nullableCount(r.answeredQuestion, 1, total), score: nullableCount(r.score, 1, 5),
    focus: r.focus === 'applied' || r.focus === 'concept' ? r.focus : null };
}
function amount(value: unknown, max: number): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || value > max) throw new ApiError('Chỉ số giọng nói không hợp lệ.');
  return value;
}
function optionalAmount(value: unknown, max: number): number | undefined {
  return value == null ? undefined : amount(value, max);
}
function oneOf<T extends string>(value: unknown, allowed: readonly T[]): T {
  if (!allowed.includes(value as T)) throw new ApiError('Phân tích giọng nói không hợp lệ.');
  return value as T;
}
export function parseVoice(value: unknown): VoiceAnswer {
  const r = record(value), m = record(r.metrics);
  const fillers: Record<string, number> = {};
  for (const [word, n] of Object.entries(record(m.fillers)).slice(0, 10)) fillers[text(word)] = amount(n, 10000);
  const metrics: VoiceMetrics = { wordCount: amount(m.wordCount, 100000), fillerCount: amount(m.fillerCount, 100000), fillers,
    repeatCount: amount(m.repeatCount, 100000) };
  for (const [key, max] of [['durationSeconds', 200], ['speakingSeconds', 200], ['pauseCount', 500], ['longestPauseSeconds', 200], ['wordsPerMinute', 2000]] as const) {
    const n = optionalAmount(m[key], max);
    if (n !== undefined) metrics[key] = n;
  }
  if (m.pace != null) {
    const pace = record(m.pace);
    metrics.pace = { label: oneOf(pace.label, ['slow', 'good', 'fast', 'too_fast'] as const), low: amount(pace.low, 1000), high: amount(pace.high, 1000) };
  }
  let delivery: VoiceDelivery | null = null;
  if (r.delivery != null) {
    const d = record(r.delivery), tone = record(d.tone), structure = record(d.structure);
    delivery = { tone: { label: oneOf(tone.label, ['confident', 'calm', 'hesitant', 'rushed', 'monotone'] as const), reason: text(tone.reason) },
      clarity: count(d.clarity, 1, 5), fluency: count(d.fluency, 1, 5),
      structure: { label: oneOf(structure.label, ['direct', 'star', 'rambling', 'unclear'] as const), note: text(structure.note) },
      vaguePhrases: list(d.vaguePhrases ?? []).map(text).slice(0, 5), tips: list(d.tips).map(text).slice(0, 4),
      rewrite: d.rewrite == null ? null : text(d.rewrite) };
  }
  return { metrics, delivery };
}
function parseStep(value: unknown): AgentStep {
  const r = record(value);
  if (typeof r.ok !== 'boolean' || typeof r.sources !== 'number' || !Number.isSafeInteger(r.sources) || r.sources < 0) throw new ApiError('Bước agent không hợp lệ.');
  const step: AgentStep = { tool: text(r.tool), source: text(r.source), ok: r.ok, sources: r.sources };
  if (r.label != null) step.label = text(r.label);
  return step;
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
    }), sources, superseded: response.superseded === true, steps: response.steps == null ? [] : list(response.steps).map(parseStep),
      interview: response.interview == null ? null : parseInterview(response.interview) };
  }
  if (r.state === 'COMPLETED' && !reply) throw new ApiError('Thiếu phản hồi đã lưu.');
  return { id: r.id, request_id: text(r.request_id), question: text(r.question),
    language: r.language as ChatTurn['language'], state: r.state as ChatTurn['state'], reply,
    error_code: r.error_code == null ? null : text(r.error_code), voice: r.voice == null ? null : parseVoice(r.voice) };
}
/** mode 'chat' lists advisor chats; 'interview' lists mock interview sessions only. */
export async function listSessions(mode: 'chat' | 'interview', before?: string) {
  const query = new URLSearchParams({ limit: '20', mode });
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
  // Agent and interview turns may run up to 35 s on the server (tool steps + answer); allow for that.
  return parseTurn(await apiClient.request(`/chat/sessions/${id}/messages`, { ...options, method: 'POST', body, timeoutMs: 45000 }));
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
/**
 * GitHub analyses the agent may read. Only runs whose status is usable (connection live, not expired, same
 * generation) are offered, matching the binding check.
 */
export async function agentGithubOptions(): Promise<{ items: ContextOption[]; unusable: number }> {
  const r = record(await apiClient.request('/github/jobs', options));
  const candidates = list(r.items).flatMap(value => {
    const item = record(value), state = text(item.state);
    return ['REVIEW', 'COMPLETED'].includes(state) ? [{ id: text(item.id), time: text(item.created_at), state }] : [];
  }).slice(0, 10);
  const checked = await Promise.all(candidates.map(async job => {
    const status = record(await apiClient.request(`/github/jobs/${encodeURIComponent(job.id)}/status`, options));
    return status.usable === true;
  }));
  const items = candidates.filter((_, index) => checked[index])
    .map(job => ({ id: job.id, time: job.time, label: `Phân tích GitHub${job.state === 'REVIEW' ? ' · chờ duyệt' : ''}` }));
  return { items, unusable: candidates.length - items.length };
}

export type PickKind = 'cv' | 'matching' | 'github';
export type AgentChoices = { choices: Record<PickKind, ContextOption[]>; githubUnusable: number };
/** CV, matching and GitHub sources an agent or interview session may read. GitHub may be unconfigured. */
export async function agentChoices(): Promise<AgentChoices> {
  const [cv, matching, github] = await Promise.all([contextOptions('cv'), contextOptions('matching'),
    agentGithubOptions().catch(() => ({ items: [], unusable: 0 }))]);
  return { choices: { cv, matching, github: github.items }, githubUnusable: github.unusable };
}
