// Interview practice uses the shared advisor API: an interview is an agent session with `interview` settings.
import { createSession, listSessions, parseVoice } from '../../shared/api/advisor.ts';
import { ApiError, apiClient, record } from '../../shared/api/client.ts';
import type { AgentSources } from '../../shared/api/advisor.ts';
import type { RecordingMetrics } from './voiceMetrics.ts';

export { readSession, deleteSession, sendMessage, agentChoices } from '../../shared/api/advisor.ts';
export type { AgentChoices, ChatSession, ChatTurn, InterviewState, PickKind, VoiceAnswer, VoiceDelivery, VoiceMetrics } from '../../shared/api/advisor.ts';

export const INTERVIEW_START = 'Bắt đầu phỏng vấn thử';
export const listInterviews = (before?: string) => listSessions('interview', before);
export function createInterview(id: string, title: string, sources: AgentSources, questionCount: number) {
  return createSession({ id, title, context: { kind: 'agent', sources, interview: { questionCount } } });
}

/** Max recording length; ~120 s of 32 kbps opus stays far below the 2 MB gateway limit. */
export const MAX_RECORDING_SECONDS = 120;

/**
 * Speech to text plus delivery analysis for one recorded answer. The audio goes to the advisor (and Google
 * Gemini) only for this; the server keeps the transcript, metrics and analysis for `requestId` (the answer
 * turn about to be sent), never the audio. The text is returned for the candidate to edit before sending.
 */
export async function transcribeAnswer(sessionId: string, audio: Blob, language: 'vi' | 'en', requestId: string,
  metrics: RecordingMetrics | null) {
  const query = new URLSearchParams({ language, requestId });
  if (metrics) for (const [key, value] of Object.entries(metrics)) query.set(key, String(Math.round(value)));
  const value = record(await apiClient.request(`/chat/sessions/${sessionId}/transcriptions?${query}`, {
    authenticated: true, gateway: true, method: 'POST', body: audio, headers: { 'Content-Type': audio.type || 'audio/webm' }, timeoutMs: 60000,
  }));
  if (typeof value.text !== 'string' || !value.text.trim()) throw new ApiError('Máy chủ không trả bản chép lời hợp lệ.');
  return { text: value.text.trim(), voice: value.voice == null ? null : parseVoice(value.voice) };
}
