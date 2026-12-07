import { useState } from 'react';
import { AccountPanel } from '../features/account/AccountPanel';
import { LiveChatPanel } from '../features/chat/LiveChatPanel';
import { createSession } from '../features/chat/api';
import { CvBuilderPanel } from '../features/cv-builder/CvBuilderPanel';
import { LiveMatchingPanel } from '../features/matching/LiveMatchingPanel';
import { advisorQuestion } from '../features/matching/MatchingResults';
import type { RequirementResult } from '../features/matching/contracts';
import { GithubPanel } from '../features/github/GithubPanel';
import type { Callback } from '../features/github/api';
import { HistoryPage } from './HistoryPage';
import type { WorkspaceView } from './WorkspacePage';
import type { ParsedArtifact } from '../shared/api/document-types';
import type { AccountUser } from '../shared/api/client';
import './workspace-ux.css';

type CvWorkspacePageProps = {
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  user: AccountUser;
  onUserChange: (user: AccountUser) => void;
  githubCallback?: Callback;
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
  const [chatId, setChatId] = useState<string>();
  const [chatTab, setChatTab] = useState<'history'|'advisor'>('history');
  const [chatDraft, setChatDraft] = useState<string>();
  const [notice, setNotice] = useState('');
  const [matchingCv, setMatchingCv] = useState<ParsedArtifact>();
  const [matchingJd, setMatchingJd] = useState<ParsedArtifact>();
  const [matchingGeneration, setMatchingGeneration] = useState(0);

  function askAdvisor(taskId: string, requirement: RequirementResult) {
    setNotice('');
    void createSession({
      id: crypto.randomUUID(),
      title: `Bổ sung: ${requirement.description.slice(0, 60)}`,
      context: { kind: 'matching', taskId },
    })
      .then((session) => {
        setChatId(session.id);
        setChatDraft(advisorQuestion(requirement));
        setChatTab('advisor');
        onView('chat');
      })
      .catch((error) => {
        setNotice(error instanceof Error ? error.message : 'Không tạo được chat.');
      });
  }

  function openGithubChat(jobId: string) {
    void createSession({
      id: crypto.randomUUID(),
      title: 'Tư vấn từ GitHub đã duyệt',
      context: { kind: 'github', githubJobId: jobId },
    })
      .then((session) => {
        setChatId(session.id);
        setChatDraft(undefined);
        setChatTab('advisor');
        onView('chat');
      })
      .catch((error) => {
        setNotice(error instanceof Error ? error.message : 'Không tạo được chat.');
      });
  }

  return (
    <>
      <div hidden={view !== 'builder'}>
        <CvBuilderPanel
          key={user.id}
          active={view === 'builder'}
          onGithub={() => onView('github')}
        />
      </div>
      {view === 'chat' && <section className="advisor-workspace">
        <div className="advisor-tabs" role="tablist" aria-label="Lịch sử và tư vấn AI">
          <button role="tab" aria-selected={chatTab==='history'} className={chatTab==='history'?'active':''} onClick={()=>setChatTab('history')}>Lịch sử CV & đối chiếu</button>
          <button role="tab" aria-selected={chatTab==='advisor'} className={chatTab==='advisor'?'active':''} onClick={()=>setChatTab('advisor')}>Tư vấn AI</button>
        </div>
        <div hidden={chatTab!=='history'}><HistoryPage key={`${user.id}-chat-history`} active={chatTab==='history'} onContinue={(cv,jd)=>{setMatchingCv(cv);setMatchingJd(jd);setMatchingGeneration(generation=>generation+1);onView('analysis');}} /></div>
        <div hidden={chatTab!=='advisor'}><LiveChatPanel key={`${user.id}-advisor-${chatId ?? ''}`} initialSessionId={chatId} initialQuestion={chatDraft} /></div>
      </section>}
      <div hidden={view !== 'github'}>
        <GithubPanel
          key={user.id}
          active={view === 'github'}
          callback={githubCallback}
          onCallbackDone={onGithubCallbackDone}
          onChat={openGithubChat}
        />
      </div>
      {notice && <p role="alert">{notice}</p>}
      <div hidden={view !== 'home'}>
        <LiveMatchingPanel
          key={`home-matching:${matchingGeneration}`}
          active={view === 'home'}
          onAskAdvisor={askAdvisor}
        />
      </div>
      <div hidden={view !== 'analysis'}>
        <LiveMatchingPanel
          key={`${matchingCv?.jobId || 'new'}:${matchingGeneration}`}
          seed={matchingCv}
          jdSeed={matchingJd}
          active={view === 'analysis'}
          onAskAdvisor={askAdvisor}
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
