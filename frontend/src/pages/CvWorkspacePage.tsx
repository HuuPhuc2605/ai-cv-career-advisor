import { useEffect, useState } from 'react';
import { AccountPanel } from '../features/account/AccountPanel';
import { LiveChatPanel } from '../features/chat/LiveChatPanel';
import { InterviewPracticePanel } from '../features/interview/InterviewPracticePanel';
import { CvBuilderPanel } from '../features/cv-builder/CvBuilderPanel';
import { LiveMatchingPanel } from '../features/matching/LiveMatchingPanel';
import type { GithubCallback } from '../features/cv-builder/api';
import { HistoryPage } from './HistoryPage';
import type { WorkspaceView } from './WorkspacePage';
import type { ParsedArtifact } from '../shared/api/document-types';
import type { AccountUser } from '../shared/api/client';
import { createSession } from '../shared/api/advisor';
import type { RequirementResult } from '../features/matching/contracts';
import './workspace-ux.css';

type CvWorkspacePageProps = {
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  user: AccountUser;
  onUserChange: (user: AccountUser) => void;
  githubCallback?: GithubCallback;
  onGithubCallbackDone: () => void;
};

export function CvWorkspacePage({
  view,
  onView,
  user,
  onUserChange,
  githubCallback,
  onGithubCallbackDone,
}: CvWorkspacePageProps) {
  // Mounted on first visit, then kept (hidden) so an interview in progress survives navigation.
  const [interviewOpened, setInterviewOpened] = useState(false);
  if (view === 'interview' && !interviewOpened) setInterviewOpened(true);
  const [chatTab, setChatTab] = useState<'history'|'advisor'>('history');
  const [matchingCv, setMatchingCv] = useState<ParsedArtifact>();
  const [matchingJd, setMatchingJd] = useState<ParsedArtifact>();
  const [matchingGeneration, setMatchingGeneration] = useState(0);
  const [advisorLaunch, setAdvisorLaunch] = useState<{ sessionId: string; question: string } | null>(null);

  useEffect(() => {
    if (view === 'chat' && advisorLaunch) setAdvisorLaunch(null);
  }, [view, advisorLaunch]);

  async function askAboutRequirement(taskId: string, requirement: RequirementResult) {
    const title = `Bổ sung: ${requirement.description}`.slice(0, 120);
    const question = `Mình muốn bổ sung yêu cầu "${requirement.description}" vào CV. Kết quả đối chiếu ghi nhận: "${requirement.reason}". Hãy tư vấn cách trình bày dựa trên trải nghiệm thật của tôi; nếu thiếu thông tin hãy hỏi thêm, không tự tạo kỹ năng, kinh nghiệm hoặc thành tích.`;
    const session = await createSession({ id: crypto.randomUUID(), title, context: { kind: 'matching', taskId } });
    setAdvisorLaunch({ sessionId: session.id, question });
    setChatTab('advisor');
    onView('chat');
  }

  return (
    <>
      <div hidden={view !== 'builder'}>
        <CvBuilderPanel
          key={user.id}
          active={view === 'builder'}
          githubCallback={githubCallback}
          onGithubCallbackDone={onGithubCallbackDone}
        />
      </div>
      {interviewOpened && <div hidden={view !== 'interview'}>
        <section className="advisor-workspace interview-workspace">
          <InterviewPracticePanel key={`${user.id}-interview`} active={view === 'interview'} />
        </section>
      </div>}
      {view === 'chat' && <section className="advisor-workspace">
        <div className="advisor-tabs" role="tablist" aria-label="Lịch sử và tư vấn AI">
          <button role="tab" aria-selected={chatTab==='history'} className={chatTab==='history'?'active':''} onClick={()=>setChatTab('history')}>Lịch sử CV & đối chiếu</button>
          <button role="tab" aria-selected={chatTab==='advisor'} className={chatTab==='advisor'?'active':''} onClick={()=>setChatTab('advisor')}>Tư vấn AI</button>
        </div>
        <div hidden={chatTab!=='history'}><HistoryPage key={`${user.id}-chat-history`} active={chatTab==='history'} onContinue={(cv,jd)=>{setMatchingCv(cv);setMatchingJd(jd);setMatchingGeneration(generation=>generation+1);onView('analysis');}} /></div>
        <div hidden={chatTab!=='advisor'}><LiveChatPanel key={`${user.id}-advisor`}
          initialSessionId={advisorLaunch?.sessionId} initialQuestion={advisorLaunch?.question} /></div>
      </section>}
      <div hidden={view !== 'home'}>
        <LiveMatchingPanel
          key={`home-matching:${matchingGeneration}`}
          active={view === 'home'}
          onAsk={askAboutRequirement}
        />
      </div>
      <div hidden={view !== 'analysis'}>
        <LiveMatchingPanel
          key={`${matchingCv?.jobId || 'new'}:${matchingGeneration}`}
          seed={matchingCv}
          jdSeed={matchingJd}
          active={view === 'analysis'}
          onAsk={askAboutRequirement}
        />
      </div>
      <div hidden={view !== 'history'}>
        <HistoryPage
          key={user.id}
          active={view === 'history'}
          onContinue={(cv, jd) => {
            setMatchingCv(cv);
            setMatchingJd(jd);
            setMatchingGeneration((generation) => generation + 1);
            onView('analysis');
          }}
        />
      </div>
      {view === 'account' && (
        <>
          <div className="page-heading">
            <div>
              <span className="eyebrow">TÀI KHOẢN</span>
              <h1>Tài khoản</h1>
              <p>Cập nhật hồ sơ, ảnh đại diện và bảo mật.</p>
            </div>
          </div>
          <AccountPanel user={user} onUserChange={onUserChange} />
        </>
      )}
      {view === 'versions' && (
        <section className="panel">
          <h1>Phiên bản CV</h1>
          <p>Quản lý phiên bản chưa được kết nối trong luồng trích xuất này.</p>
        </section>
      )}
    </>
  );
}
