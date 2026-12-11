import { useEffect, useRef, useState } from 'react';
import {
  LogOut,
  Sparkles,
  Menu,
  X,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react';
import { animate } from 'animejs';
import { Brand } from '../shared/ui/Brand';
import { ThemeToggle } from '../shared/ui/ThemeToggle';
import { AuthPanel } from '../features/auth/AuthPanel';
import { LandingPage } from '../pages/LandingPage';
import { WorkspacePage } from '../pages/WorkspacePage';
import type { WorkspaceView } from '../pages/WorkspacePage';
import { useSession } from '../features/auth/useSession';
import { apiClient, ApiError } from '../shared/api/client';
import { ChatBubble } from '../features/chat/ChatBubble';
import type { GithubCallback } from '../features/cv-builder/api';
import { useAccountAccess } from '../features/auth/useAccountAccess';
import { AdminPage } from '../pages/AdminPage';
import { AccessGate } from '../shared/ui/AccessGate';
import { demoNavigation, userNavigation } from './navigation/workspace-navigation';

const MOBILE_WORKSPACE_QUERY = '(max-width: 900px)';

function takeGithubCallback(): GithubCallback | undefined {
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
  // After GitHub OAuth the user lands back on the CV builder, which finishes the link.
  const [view, setView] = useState<WorkspaceView>(githubCallback?'builder':'home');
  useEffect(() => {
    const pop=()=>{setPath(window.location.pathname);setMenu(false);};
    window.addEventListener('popstate',pop); return ()=>window.removeEventListener('popstate',pop);
  },[]);
  useEffect(() => {
    if (!isDemo && screen === 'workspace' && accountAccess.status === 'admin' && (!path.startsWith('/admin') || path === '/admin/login')) goPath('/admin', true);
  },[accountAccess.status,screen,isDemo,path]);
  const [menu, setMenu] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobile, setMobile] = useState(() => window.matchMedia(MOBILE_WORKSPACE_QUERY).matches);
  const sidebar = useRef<HTMLElement>(null);
  const menuTrigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const media = window.matchMedia(MOBILE_WORKSPACE_QUERY);
    const changed = () => {
      setMobile(media.matches);
      if (media.matches) setSidebarCollapsed(false);
      else setMenu(false);
    };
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
  useEffect(() => {
    // A live access token already published by the in-memory client is enough
    // to render the workspace. The server remains authoritative for every
    // protected request; this only avoids a duplicate bootstrap round-trip.
    if (authSession) {
      setIsDemo(false);
      setScreen('workspace');
      setChecking(false);
      return;
    }
    void restoreSession();
  }, [authSession]);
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
  useEffect(() => {
    if (checking || screen !== 'workspace' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const main = document.getElementById('main');
    if (!main) return;
    const animation = animate(main, {
      opacity: [0.45, 1],
      translateY: [8, 0],
      duration: 420,
      easing: 'cubicBezier(.22, 1, .36, 1)',
    });
    return () => { animation.pause(); };
  }, [checking, screen, view]);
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
    setIsDemo(false); setSessionNotice(''); setView(githubCallback?'builder':'home');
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
  const nav = user ? userNavigation : demoNavigation;
  const navActive = (id: WorkspaceView) =>
    id === 'home' ? view === 'home' || view === 'analysis' :
    id === 'builder' ? view === 'builder' :
    view === id;
  return (
    <div className={`app-shell ${user ? 'connected-workspace' : ''} ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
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
        {!mobile && <button
          className="sidebar-collapse-toggle"
          type="button"
          aria-label={sidebarCollapsed ? 'Mở rộng menu' : 'Thu gọn menu'}
          title={sidebarCollapsed ? 'Mở rộng menu' : 'Thu gọn menu'}
          aria-pressed={sidebarCollapsed}
          onClick={() => setSidebarCollapsed(value => !value)}
        >
          {sidebarCollapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
        </button>}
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
              className={navActive(item.id) ? 'active' : ''}
              aria-current={navActive(item.id) ? 'page' : undefined}
              aria-label={item.id === 'analysis' ? 'Đối chiếu CV' : undefined}
              onClick={() => navigate(item.id)}
            >
              <item.icon size={19} />
              <span>{item.label}</span>
              {navActive(item.id) && <span className="nav-dot" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-user">
          <span className="user-avatar">{user?.avatarData ? <img src={user.avatarData} alt="" /> : initial}</span>
          <div>
            <strong>{user?.fullName || 'Ứng viên mẫu'}</strong>
            <small>{user ? 'Đã đăng nhập' : 'Phiên demo'}</small>
          </div>
          <button className="sidebar-logout" onClick={() => void logout()} disabled={loggingOut} aria-label={user ? 'Đăng xuất' : 'Thoát demo và xóa phiên'}>
            <LogOut size={18} />
            <span>{loggingOut ? 'Đang thoát…' : 'Đăng xuất'}</span>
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
            <span className="workspace-context">CVision AI <span aria-hidden="true">/</span> Không gian CV</span>
          </div>
          <div className="row">
            <ThemeToggle inline />
            <span className="demo-badge">
              <span className="live-dot" /> {user ? 'Tài khoản đã kết nối' : 'Demo tương tác'}
            </span>
          </div>
        </header>
        {!user && <div className="demo-banner">
          <Sparkles size={14} />
          <span>
            {user ? 'Đọc lại thông tin trong CV, giữ nguyên kinh nghiệm và kỹ năng của bạn.' : 'Khám phá giao diện với dữ liệu mẫu. Phiên demo không upload tài liệu lên máy chủ.'}
          </span>
        </div>}
        <main id="main" tabIndex={-1} className="workspace-main" data-workspace-content>
          <WorkspacePage key={`${session}-${user?.id || 'demo'}`} view={view} onView={navigate} user={user} onUserChange={apiClient.updateUser} githubCallback={githubCallback} onGithubCallbackDone={()=>setGithubCallback(undefined)} />
        </main>
        <footer className="workspace-footer">
          <span>CVision AI · Đồng hành cùng bước tiến của bạn.</span>
          <span>Hỗ trợ Việt & Anh</span>
        </footer>
        {user && view !== 'chat' && view !== 'interview' && <ChatBubble key={user.id} />}
      </div>
    </div>
  );
}
