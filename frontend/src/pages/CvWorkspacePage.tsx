import { useState } from 'react';
import { AccountPanel } from '../features/account/AccountPanel';
import { LiveChatPanel } from '../features/chat/LiveChatPanel';
import { createSession } from '../features/chat/api';
import { CvBuilderPanel } from '../features/cv-builder/CvBuilderPanel';
import { LiveMatchingPanel } from '../features/matching/LiveMatchingPanel';
import { LiveParserPanel } from '../features/documents/LiveParserPanel';
import { GithubPanel } from '../features/github/GithubPanel';
import type { Callback } from '../features/github/api';
import { HistoryPage } from './HistoryPage';
import type { WorkspaceView } from './WorkspacePage';
import type { ParsedArtifact } from '../shared/api/document-types';
import type { AccountUser } from '../shared/api/client';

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
  const [notice, setNotice] = useState('');
  const [matchingCv, setMatchingCv] = useState<ParsedArtifact>();
  const [matchingJd, setMatchingJd] = useState<ParsedArtifact>();
  const [matchingGeneration, setMatchingGeneration] = useState(0);

  function openGithubChat(jobId: string) {
    void createSession({
      id: crypto.randomUUID(),
      title: 'Tư vấn từ GitHub đã duyệt',
      context: { kind: 'github', githubJobId: jobId },
    })
      .then((session) => {
        setChatId(session.id);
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
      {view === 'chat' && (
        <LiveChatPanel key={user.id} initialSessionId={chatId} />
      )}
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
        <div id="cv-parser-panel" className="dashboard-parser-panel">
          <LiveParserPanel
            onParsed={(artifact) => {
              setMatchingCv(artifact);
              setMatchingJd(undefined);
            }}
            onDocumentChange={() => {
              setMatchingCv(undefined);
              setMatchingJd(undefined);
              setMatchingGeneration((generation) => generation + 1);
            }}
            onMatch={() => onView('analysis')}
          />
        </div>
      </div>
      <div hidden={view !== 'analysis'}>
        <LiveMatchingPanel
          key={`${matchingCv?.jobId || 'new'}:${matchingGeneration}`}
          seed={matchingCv}
          jdSeed={matchingJd}
          active={view === 'analysis'}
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
