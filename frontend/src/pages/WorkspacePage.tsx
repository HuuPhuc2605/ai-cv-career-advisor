import { useState } from 'react';
import { UploadPanel } from '../features/documents/UploadPanel';
import type { SelectedDocument } from '../features/documents/UploadPanel';
import { ReviewPanel } from '../features/documents/ReviewPanel';
import { AnalysisPanel } from '../features/analysis/AnalysisPanel';
import { ChatPanel } from '../features/chat/ChatPanel';
import { LiveChatPanel } from '../features/chat/LiveChatPanel';
import { createSession } from '../features/chat/api';
import { GithubPanel } from '../features/github/GithubPanel';
import { CvBuilderPanel } from '../features/cv-builder/CvBuilderPanel';
import type { Callback } from '../features/github/api';
import { EditorPanel } from '../features/cv-editor/EditorPanel';
import { AccountPanel } from '../features/account/AccountPanel';
import { LiveParserPanel } from '../features/documents/LiveParserPanel';
import { LiveMatchingPanel } from '../features/matching/LiveMatchingPanel';
import { HistoryPage } from './HistoryPage';
import type { ParsedArtifact } from '../shared/api/document-types';
import type { AccountUser } from '../shared/api/client';
import {
  sampleCv,
  sampleJd,
  sampleSkills,
  sampleSuggestions,
} from '../mocks/fixtures';
import {
  ArrowRight,
  FileText,
  Plus,
  Check,
  ShieldCheck,
  Clock3,
  Sparkles,
  ArrowLeft,
} from 'lucide-react';
export type WorkspaceView = 'home' | 'analysis' | 'versions' | 'account' | 'history' | 'chat' | 'github' | 'builder';
export function WorkspacePage({
  view,
  onView,
  user,
  onUserChange,
  githubCallback,
  onGithubCallbackDone,
}: {
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  user?: AccountUser;
  onUserChange: (user: AccountUser) => void;
  githubCallback?: Callback;
  onGithubCallbackDone: () => void;
}) {
  const [cv, setCv] = useState<SelectedDocument | null>(null);
  const [chatId,setChatId]=useState<string>();
  const [jd, setJd] = useState<SelectedDocument | null>(null);
  const [cvText, setCvText] = useState(sampleCv);
  const [jdText, setJdText] = useState(sampleJd);
  const [step, setStep] = useState<'upload' | 'review' | 'result'>('upload');
  const [revision, setRevision] = useState(1);
  const [target, setTarget] = useState('Frontend Intern');
  const [resultTab, setResultTab] = useState<'analysis' | 'edit'>('analysis');
  const [notice, setNotice] = useState('');
  const [matchingCv, setMatchingCv] = useState<ParsedArtifact | undefined>();
  const [matchingJd, setMatchingJd] = useState<ParsedArtifact | undefined>();
  const [matchingGeneration, setMatchingGeneration] = useState(0);
  function reset() {
    setCv(null);
    setJd(null);
    setCvText(sampleCv);
    setJdText(sampleJd);
    setStep('upload');
    setRevision((old) => old + 1);
    setNotice('');
    onView('home');
  }
  function sample() {
    setCv({ name: 'CV_Frontend_mau.pdf', valid: true, error: null });
    setJd({ name: 'JD_Frontend_mau.pdf', valid: true, error: null });
    setStep('review');
    onView('analysis');
  }
  const hasJd = Boolean(jd);
  const completed = step === 'result';
  if (user) {
    return <>
      <div hidden={view !== 'builder'}><CvBuilderPanel key={user.id} active={view === 'builder'} onGithub={() => onView('github')} /></div>
      {view === 'chat' && <LiveChatPanel key={user.id} initialSessionId={chatId} />}
      <div hidden={view !== 'github'}><GithubPanel key={user.id} active={view==='github'} callback={githubCallback} onCallbackDone={onGithubCallbackDone} onChat={id=>{
        void createSession({id:crypto.randomUUID(),title:'Tư vấn từ GitHub đã duyệt',context:{kind:'github',githubJobId:id}}).then(s=>{setChatId(s.id);onView('chat');}).catch(e=>setNotice(e instanceof Error?e.message:'Không tạo được chat.'));
      }} /></div>
      {notice && <p role="alert">{notice}</p>}
      <div hidden={view !== 'home'}><LiveParserPanel onParsed={artifact => { setMatchingCv(artifact); setMatchingJd(undefined); }} onDocumentChange={() => { setMatchingCv(undefined); setMatchingJd(undefined); setMatchingGeneration(n => n + 1); }} onMatch={() => onView('analysis')} /></div>
      <div hidden={view !== 'analysis'}><LiveMatchingPanel key={`${matchingCv?.jobId || 'new'}:${matchingGeneration}`} seed={matchingCv} jdSeed={matchingJd} active={view === 'analysis'} /></div>
      <div hidden={view !== 'history'}><HistoryPage key={user.id} active={view==='history'} onContinue={(cv, jd) => { setMatchingCv(cv); setMatchingJd(jd); setMatchingGeneration(n => n + 1); onView('analysis'); }} /></div>
      {view === 'account' && <><div className="page-heading"><div><span className="eyebrow">TÀI KHOẢN & QUYỀN RIÊNG TƯ</span>
        <h1>Thông tin và lựa chọn của bạn.</h1><p>Quản lý hồ sơ và quyền sử dụng dữ liệu tại một nơi.</p></div></div>
        <AccountPanel user={user} onUserChange={onUserChange} onDelete={reset} /></>}
      {view === 'versions' && <section className="panel"><h1>Phiên bản CV</h1><p>Quản lý phiên bản chưa được kết nối trong luồng trích xuất này.</p></section>}
    </>;
  }
  if (view === 'account')
    return (
      <>
        <div className="page-heading">
          <div>
            <span className="eyebrow">TÀI KHOẢN & QUYỀN RIÊNG TƯ</span>
            <h1>Dữ liệu của bạn. Lựa chọn của bạn.</h1>
            <p>{user ? 'Hồ sơ và consent được lưu vào tài khoản của bạn.' : 'Thiết lập minh họa, chưa lưu lên máy chủ.'}</p>
          </div>
        </div>
        <AccountPanel
          user={user}
          onUserChange={onUserChange}
          onDelete={() => {
            reset();
            setNotice(
              'Đã đặt lại dữ liệu demo trong bộ nhớ; không có dữ liệu máy chủ được xóa.',
            );
          }}
        />
      </>
    );
  if (view === 'versions')
    return (
      <>
        <div className="page-heading">
          <div>
            <span className="eyebrow">LỊCH SỬ HỒ SƠ</span>
            <h1>Những bước tiến được lưu lại.</h1>
            <p>Bản gốc và phiên bản đã duyệt luôn được phân biệt.</p>
          </div>
        </div>
        <section className="panel">
          <div className="panel-title">
            <h2>Phiên hiện tại</h2>
            <span className="badge neutral">CHỈ TRONG BỘ NHỚ</span>
          </div>
          {completed ? (
            <div className="version-row">
              <span className="icon-tile">
                <FileText size={23} />
              </span>
              <div>
                <strong>CV Frontend · Đầu vào v{revision}</strong>
                <p className="caption">
                  Có kết quả mẫu · Đề xuất cần được duyệt riêng
                </p>
              </div>
              <button
                className="button secondary"
                onClick={() => {
                  onView('analysis');
                  setResultTab('edit');
                }}
              >
                Xem đề xuất <ArrowRight size={16} />
              </button>
            </div>
          ) : (
            <div className="empty-state">
              <FileText size={38} />
              <h3>Chưa có phiên bản trong demo</h3>
              <p>Bắt đầu bằng CV của bạn hoặc dùng hồ sơ mẫu.</p>
              <button className="button" onClick={() => onView('home')}>
                Tạo phân tích mới <Plus size={16} />
              </button>
            </div>
          )}
        </section>
      </>
    );
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">
            {step === 'result'
              ? 'HIỂU CV. HIỂU CƠ HỘI.'
              : 'MỘT BƯỚC NHỎ CHO CƠ HỘI MỚI'}
          </span>
          <h1>
            {step === 'result'
              ? 'Nhìn rõ điểm mạnh của bạn.'
              : step === 'review'
                ? 'Đúng đầu vào. Đúng định hướng.'
                : 'Chào bạn, cùng làm CV tốt hơn.'}
          </h1>
          <p>
            {step === 'result'
              ? 'Kết quả và đề xuất dùng hồ sơ giả lập, chưa phân tích tệp cá nhân.'
              : 'Tải hồ sơ, tìm điểm sáng và hoàn thiện câu chuyện của bạn.'}
          </p>
        </div>
        <button className="button secondary" onClick={reset}>
          <Plus size={16} /> Phân tích mới
        </button>
      </div>
      {notice && (
        <p className="form-message" role="status">
          {notice}
        </p>
      )}
      <div className="stepper" aria-label="Các bước phân tích">
        {['Tài liệu', 'Kiểm tra nội dung', 'Phân tích & chỉnh sửa'].map(
          (name, i) => {
            const current = step === 'upload' ? 0 : step === 'review' ? 1 : 2;
            return (
              <div
                className={
                  i === current ? 'current' : i < current ? 'complete' : ''
                }
                key={name}
                aria-current={i === current ? 'step' : undefined}
              >
                <span>{i < current ? <Check size={13} /> : i + 1}</span>
                {name}
              </div>
            );
          },
        )}
      </div>
      {step === 'upload' && (
        <>
          <UploadPanel
            cv={cv}
            jd={jd}
            onSelect={(kind, file) => {
              if (kind === 'cv') setCv(file);
              else setJd(file);
            }}
            onContinue={() => {
              setStep('review');
              onView('analysis');
            }}
            onSample={sample}
          />
          <div className="below-upload">
            <section className="panel how-card">
              <span className="eyebrow">BẠN LUÔN NẮM QUYỀN CHỦ ĐỘNG</span>
              <h3>
                Một người đồng hành,
                <br />
                không thay bạn quyết định.
              </h3>
              <p>
                Kiểm tra dữ liệu trước phân tích, xem lý do của từng đề xuất và
                chỉ áp dụng điều bạn đồng ý.
              </p>
              <div className="caption">
                <ShieldCheck size={16} /> CV gốc luôn được giữ nguyên
              </div>
            </section>
            <section className="panel recent-card">
              <div className="panel-title">
                <h2>Phiên phân tích</h2>
                <Clock3 size={18} />
              </div>
              <div className="empty-inline">
                <span className="icon-tile">
                  <FileText size={23} />
                </span>
                <div>
                  <strong>Chưa có phiên nào</strong>
                  <p>Bước tiến đầu tiên bắt đầu từ đây.</p>
                </div>
              </div>
              <button className="link-button" onClick={sample}>
                Khám phá hồ sơ mẫu <ArrowRight size={15} />
              </button>
            </section>
          </div>
        </>
      )}
      {step === 'review' && (
        <ReviewPanel
          key={revision}
          hasJd={hasJd}
          cvText={cvText}
          jdText={jdText}
          onChange={(kind, value) =>
            kind === 'cv' ? setCvText(value) : setJdText(value)
          }
          onBack={() => setStep('upload')}
          onConfirm={(value) => {
            setTarget(value);
            setStep('result');
            setResultTab('analysis');
            setNotice(
              'Kết quả cố định từ hồ sơ mẫu. Nội dung bạn sửa chưa được AI phân tích.',
            );
          }}
        />
      )}
      {step === 'result' && (
        <>
          <div className="result-toolbar">
            <div className="tabs" role="group" aria-label="Nội dung kết quả">
              <button
                className={resultTab === 'analysis' ? 'active' : ''}
                aria-pressed={resultTab === 'analysis'}
                onClick={() => setResultTab('analysis')}
              >
                Phân tích CV
              </button>
              <button
                className={resultTab === 'edit' ? 'active' : ''}
                aria-pressed={resultTab === 'edit'}
                onClick={() => setResultTab('edit')}
              >
                Đề xuất chỉnh sửa <span>2</span>
              </button>
            </div>
            <button
              className="link-button"
              onClick={() => {
                setRevision((old) => old + 1);
                setStep('upload');
                setNotice(
                  'Đang tạo đầu vào mới. Kết quả và đề xuất cũ không áp dụng cho bản mới.',
                );
              }}
            >
              <ArrowLeft size={15} /> Thay tài liệu
            </button>
          </div>
          <div hidden={resultTab !== 'analysis'}>
            <div className="analysis-layout">
              <div>
                <AnalysisPanel
                  skills={sampleSkills}
                  hasJd={hasJd}
                  target={target}
                  onEdit={() => setResultTab('edit')}
                />
                <div className="analysis-footnote">
                  <Sparkles size={16} /> Thêm thông tin thật để AI có cơ sở đề
                  xuất tốt hơn.
                </div>
              </div>
              <ChatPanel key={revision} />
            </div>
          </div>
          <div hidden={resultTab !== 'edit'}>
            <EditorPanel
              key={revision}
              revision={revision}
              suggestions={sampleSuggestions}
            />
          </div>
        </>
      )}
    </>
  );
}
