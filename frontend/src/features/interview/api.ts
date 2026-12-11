// Interview practice uses the shared advisor API: an interview is an agent session with `interview` settings.
import { createSession, listSessions } from '../../shared/api/advisor.ts';
import type { AgentSources } from '../../shared/api/advisor.ts';

export { readSession, deleteSession, sendMessage, agentChoices } from '../../shared/api/advisor.ts';
export type { AgentChoices, ChatSession, ChatTurn, InterviewState, PickKind } from '../../shared/api/advisor.ts';

export const INTERVIEW_START = 'Bắt đầu phỏng vấn thử';
export const listInterviews = (before?: string) => listSessions('interview', before);
export function createInterview(id: string, title: string, sources: AgentSources, questionCount: number) {
  return createSession({ id, title, context: { kind: 'agent', sources, interview: { questionCount } } });
}
