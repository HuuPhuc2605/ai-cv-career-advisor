// Interview practice uses the shared advisor API: an interview is an agent session with `interview` settings.
import { createSession, listSessions } from '../../shared/api/advisor.ts';
import { ApiError, apiClient, record } from '../../shared/api/client.ts';
import type { AgentSources } from '../../shared/api/advisor.ts';

export { readSession, deleteSession, sendMessage, agentChoices } from '../../shared/api/advisor.ts';
export type { AgentChoices, ChatSession, ChatTurn, InterviewState, PickKind } from '../../shared/api/advisor.ts';

export const INTERVIEW_START = 'Bắt đầu phỏng vấn thử';
export const listInterviews = (before?: string) => listSessions('interview', before);
export function createInterview(id: string, title: string, sources: AgentSources, questionCount: number) {
  return createSession({ id, title, context: { kind: 'agent', sources, interview: { questionCount } } });
}

/** Max recording length; ~120 s of 32 kbps opus stays far below the 2 MB gateway limit. */
export const MAX_RECORDING_SECONDS = 120;

/**
 * Speech to text for one recorded answer. The audio goes to the advisor (and Google Gemini) only to be
 * transcribed; the server stores nothing. The text is returned for the candidate to edit before sending.
 */
export async function transcribeAnswer(sessionId: string, audio: Blob, language: 'vi' | 'en') {
  const type = audio.type || 'audio/webm';
  const value = record(await apiClient.request(`/chat/sessions/${sessionId}/transcriptions?language=${language}`, {
    authenticated: true, gateway: true, method: 'POST', body: audio, headers: { 'Content-Type': type }, timeoutMs: 45000,
  }));
  if (typeof value.text !== 'string' || !value.text.trim()) throw new ApiError('Máy chủ không trả bản chép lời hợp lệ.');
  return value.text.trim();
}
