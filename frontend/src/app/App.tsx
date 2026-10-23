import { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard,
  ScanLine,
  Files,
  History,
  Settings2,
  LogOut,
  ArrowUpRight,
  Sparkles,
  Menu,
  X,
} from 'lucide-react';
import { Brand } from '../shared/ui/Brand';
import { ThemeToggle } from '../shared/ui/ThemeToggle';
import { AuthPanel } from '../features/auth/AuthPanel';
import { LandingPage } from '../pages/LandingPage';
import { WorkspacePage } from '../pages/WorkspacePage';
import type { WorkspaceView } from '../pages/WorkspacePage';
import { useSession } from '../features/auth/useSession';
import { apiClient, ApiError } from '../shared/api/client';
import { ChatBubble } from '../features/chat/ChatBubble';
import type { Callback } from '../features/github/api';
import { useAccountAccess } from '../features/auth/useAccountAccess';
import { AdminPage } from '../pages/AdminPage';
import { AccessGate } from '../shared/ui/AccessGate';
function takeGithubCallback(): Callback | undefined {
  const params=new URLSearchParams(window.location.search);
  if(!params.has('code')&&!params.has('state'))return;
  const code=params.get('code'),state=params.get('state');
  window.history.replaceState(null,'',window.location.pathname);
  return code&&state ? {code,state} : undefined;
}
export function App() {
  const [githubCallback,setGithubCallback]=useState(takeGithubCallback);
  const authSession = useSession();
  const accountAccess = useAccountAccess(authSession?.user.id);
  const [path,setPath] = useState(window.location.pathname);
  const [checking, setChecking] = useState(true);
  const [isDemo, setIsDemo] = useState(false);
  const [sessionNotice, setSessionNotice] = useState('');
  const [loggingOut, setLoggingOut] = useState(false);
  const [screen, setScreen] = useState<'landing' | 'auth' | 'workspace'>(
    path.startsWith('/admin') ? 'auth' : 'landing',
  );
  const [view, setView] = useState<WorkspaceView>(githubCallback?'github':'home');
  useEffect(() => {
    const pop=()=>{setPath(window.location.pathname);setMenu(false);};
    window.addEventListener('popstate',pop); return ()=>window.removeEventListener('popstate',pop);
  },[]);
  useEffect(() => {
    if (!isDemo && screen === 'workspace' && accountAccess.status === 'admin' && (!path.startsWith('/admin') || path === '/admin/login')) goPath('/admin', true);
  },[accountAccess.status,screen,isDemo,path]);
  const [menu, setMenu] = useState(false);
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 800px)').matches);
  const sidebar = useRef<HTMLElement>(null);
  const menuTrigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const media = window.matchMedia('(max-width: 800px)');
    const changed = () => { setMobile(media.matches); if (!media.matches) setMenu(false); };
    media.addEventListener('change', changed);
    return () => media.removeEventListener('change', changed);
  }, []);
  useEffect(() => {
    if (!mobile || !menu) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    sidebar.current?.querySelector<HTMLButtonElement>('.mobile-only')?.focus();
    function keyboard(event: KeyboardEvent) {
      if (event.key === 'Escape') { event.preventDefault(); setMenu(false); requestAnimationFrame(() => menuTrigger.current?.focus()); }
      if (event.key === 'Tab') {
        const controls = sidebar.current?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)');
        if (!controls?.length) return;
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    }
    document.addEventListener('keydown', keyboard);
    return () => { document.body.style.overflow = previousOverflow; document.removeEventListener('keydown', keyboard); };
  }, [mobile, menu]);
  const [session, setSession] = useState(0);
  async function restoreSession() {
    setChecking(true); setSessionNotice('');
    try { await apiClient.refresh(); setIsDemo(false); setScreen('workspace'); }
    catch (error) {
      if (!(error instanceof ApiError) || (error.status !== 401 && error.status !== 400)) {
        setSessionNotice(error instanceof Error ? error.message : 'Không thể kiểm tra phiên.');
      }
    } finally { setChecking(false); }
  }
  useEffect(() => { void restoreSession(); }, []);
  useEffect(() => {
    if (!checking && !isDemo && screen === 'workspace' && !authSession) {
      setScreen('auth'); setView('home'); setSession((old) => old + 1);
    }
  }, [authSession, checking, isDemo, screen]);
  async function logout() {
    if (isDemo) { leave(); return; }
    setLoggingOut(true);
    try { await apiClient.logout(); setSessionNotice(''); }
    catch (error) { setSessionNotice(`Đã thoát trên trình duyệt; chưa xác nhận thu hồi phiên máy chủ. ${error instanceof Error ? error.message : ''}`); }
    finally { leave(path.startsWith('/admin')); setLoggingOut(false); }
  }
  useEffect(() => {
    if (accountAccess.status === 'admin' && !isDemo && screen === 'workspace') return;
    window.scrollTo(0, 0);
    document.title = `CVision AI · ${screen === 'workspace' ? isDemo ? 'Không gian trải nghiệm' : 'Không gian CV' : screen === 'auth' ? 'Đăng nhập' : 'Một CV xứng tầm'}`;
    document.getElementById('main')?.focus();
  }, [screen, view, isDemo, accountAccess.status]);
  function demo() {
    setIsDemo(true);
    setSession((old) => old + 1);
    setView('home');
    setScreen('workspace');
  }
  function goPath(next: string, replace = false) {
    if (window.location.pathname !== next) window.history[replace ? 'replaceState' : 'pushState'](null,'',next);
    setPath(next);
  }
  function navigate(next: WorkspaceView) {
    setView(next);
    setMenu(false);
  }
  function leave(adminLogin = false) {
    goPath(adminLogin ? '/admin/login' : '/', true);
    setScreen(adminLogin ? 'auth' : 'landing');
    setView('home');
    setMenu(false);
    setSession((old) => old + 1);
  }
  function authenticated() {
    setIsDemo(false); setSessionNotice(''); setView(githubCallback?'github':'home');
    setSession((old) => old + 1); setScreen('workspace');
  }
  if (checking) return <main className="session-status panel" aria-busy="true"><p role="status">Đang kiểm tra phiên đăng nhập…</p></main>;
  if (screen === 'landing')
    return (
      <>
        <a className="skip-link" href="#main">
          Đến nội dung chính
        </a>
        {sessionNotice && <div className="panel session-status"><p role="alert">{sessionNotice}</p><button className="button secondary" onClick={() => void restoreSession()}>Kiểm tra lại kết nối</button></div>}
        <LandingPage onStart={() => authSession ? authenticated() : setScreen('auth')} onDemo={demo} />
      </>
    );
  if (screen === 'auth') return <><AuthPanel admin={path.startsWith('/admin')} onDemo={demo} onBack={()=>leave()} onAuthenticated={authenticated} />{sessionNotice && <p className="session-status" role="alert">{sessionNotice}</p>}</>;
  const user = isDemo ? undefined : authSession?.user;
  if (user) {
    if (accountAccess.status === 'checking') return <AccessGate pending onLogout={()=>void logout()} />;
    if (accountAccess.status === 'error') return <AccessGate message={accountAccess.message} onRetry={accountAccess.retry} onLogout={()=>void logout()} />;
    if (accountAccess.status === 'denied' || (accountAccess.status === 'user' && path.startsWith('/admin'))) return <AccessGate denied onLogout={()=>void logout()}
      onWorkspace={accountAccess.status==='user'?()=>{goPath('/',true);setView('home');}:undefined} />;
    if (accountAccess.status === 'admin') return <AdminPage key={user.id} user={user} path={path === '/admin/login' || !path.startsWith('/admin') ? '/admin' : path}
      onNavigate={goPath} onLogout={()=>void logout()} loggingOut={loggingOut} onAccessDenied={accountAccess.deny} />;
  }
  const initial = (user?.fullName || user?.email || 'A').slice(0, 1).toUpperCase();
  const nav = user ? [
    { id: 'home', label: 'Trích xuất CV', icon: ScanLine },
    { id: 'analysis', label: 'Đối chiếu CV', icon: Files },
    { id: 'history', label: 'Lịch sử', icon: History },
    { id: 'chat', label: 'Tư vấn AI', icon: Sparkles },
    { id: 'github', label: 'GitHub & CV', icon: Files },
    { id: 'builder', label: 'Tạo CV & PDF', icon: Files },
    { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
  ] satisfies { id: WorkspaceView; label: string; icon: typeof Files }[] : [
    { id: 'home', label: 'Tổng quan', icon: LayoutDashboard },
    { id: 'analysis', label: 'Phân tích CV', icon: ScanLine },
    { id: 'versions', label: 'Phiên bản CV', icon: Files },
    { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
  ] satisfies { id: WorkspaceView; label: string; icon: typeof Files }[];
  return (
    <div className={`app-shell ${user ? 'connected-workspace' : ''}`}>
      <a className="skip-link" href="#main">
        Đến nội dung chính
      </a>
      {menu && (
        <button
          className="sidebar-scrim"
          aria-label="Đóng menu"
          onClick={() => setMenu(false)}
        />
      )}
      <aside ref={sidebar} className={`sidebar ${menu ? 'open' : ''}`} inert={mobile && !menu}
        role={mobile && menu ? 'dialog' : undefined} aria-modal={mobile && menu ? true : undefined} aria-label="Menu không gian CV">
        <div className="sidebar-brand">
          <button
            className="brand-button"
            onClick={() => user ? navigate('home') : leave()}
            aria-label="Về trang chủ"
          >
            <Brand />
          </button>
          <button
            className="icon-button mobile-only"
            aria-label="Đóng menu"
            onClick={() => setMenu(false)}
          >
            <X size={20} />
          </button>
        </div>
        <span className="nav-caption">KHÔNG GIAN LÀM VIỆC</span>
        <nav aria-label="Điều hướng workspace">
          {nav.map((item) => (
            <button
              key={item.id}
              className={view === item.id ? 'active' : ''}
              aria-current={view === item.id ? 'page' : undefined}
              onClick={() => navigate(item.id)}
            >
              <item.icon size={19} />
              <span>{item.label}</span>
              {view === item.id && <span className="nav-dot" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-tip">
          <span className="icon-tile">
            <Sparkles size={21} />
          </span>
          <strong>Một CV, nhiều cơ hội.</strong>
          <p>Làm nổi bật kinh nghiệm thật của bạn, từng dòng một.</p>
          <button className="link-button" onClick={() => navigate(user ? 'home' : 'analysis')}>
            Bắt đầu khám phá <ArrowUpRight size={14} />
          </button>
        </div>
        <div className="sidebar-user">
          <span className="user-avatar">{initial}</span>
          <div>
            <strong>{user?.fullName || 'Ứng viên mẫu'}</strong>
            <small>{user ? 'Đã đăng nhập' : 'Phiên demo'}</small>
          </div>
          <button
            className="icon-button"
            onClick={() => void logout()}
            disabled={loggingOut}
            aria-label={user ? 'Đăng xuất' : 'Thoát demo và xóa phiên'}
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
      <div className="workspace-body" inert={mobile && menu}>
        <header className="workspace-header">
          <div className="row">
            <button
              className="icon-button mobile-only"
              aria-label="Mở menu"
              ref={menuTrigger}
              aria-expanded={menu}
              onClick={() => setMenu(true)}
            >
              <Menu size={22} />
            </button>
            <span>
              Không gian CV <span className="breadcrumb-divider">/</span>
              <strong>{nav.find((item) => item.id === view)?.label}</strong>
            </span>
          </div>
          <div className="row">
            <ThemeToggle inline />
            <span className="demo-badge">
              <span className="live-dot" /> {user ? 'Tài khoản đã kết nối' : 'Demo tương tác'}
            </span>
            <span className="header-avatar">{initial}</span>
          </div>
        </header>
        {!user && <div className="demo-banner">
          <Sparkles size={14} />
          <span>
            {user ? 'Đọc lại thông tin trong CV, giữ nguyên kinh nghiệm và kỹ năng của bạn.' : 'Khám phá giao diện với dữ liệu mẫu. Phiên demo không upload tài liệu lên máy chủ.'}
          </span>
        </div>}
        <main id="main" tabIndex={-1} className="workspace-main">
          <WorkspacePage key={`${session}-${user?.id || 'demo'}`} view={view} onView={navigate} user={user} onUserChange={apiClient.updateUser} githubCallback={githubCallback} onGithubCallbackDone={()=>setGithubCallback(undefined)} />
        </main>
        <footer className="workspace-footer">
          <span>CVision AI · Đồng hành cùng bước tiến của bạn.</span>
          <span>Hỗ trợ Việt & Anh</span>
        </footer>
        {user && view !== 'chat' && <ChatBubble key={user.id} />}
      </div>
    </div>
  );
}
