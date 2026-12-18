import { useEffect, useState } from 'react';
import { BrowserRouter, Link, Navigate, matchRoutes, useLocation, useNavigate } from 'react-router-dom';
import { AuthPanel, type AuthScreen } from '../features/auth/AuthPanel';
import { LandingPage } from '../pages/LandingPage';
import type { WorkspaceView } from '../pages/WorkspacePage';
import { useSession } from '../features/auth/useSession';
import { apiClient, ApiError } from '../shared/api/client';
import type { GithubCallback } from '../features/cv-builder/api';
import { useAccountAccess } from '../features/auth/useAccountAccess';
import { adminNavigation } from '../features/admin/navigation';
import { AdminPage as AdminLayout } from '../pages/AdminPage';
import { AccessGate } from '../shared/ui/AccessGate';
import { WorkspaceLayout } from './WorkspaceLayout';
import { authPaths, demoPaths, workspacePaths } from './navigation/paths';

function routesFor<T extends string>(paths: Partial<Record<T, string>>) {
  return (Object.keys(paths) as T[]).map(value => ({ path: paths[value], value }));
}

const workspace = routesFor(workspacePaths);
const demos = routesFor(demoPaths);
const auth = routesFor(authPaths);
const adminAuth = routesFor({
  login: '/admin/login',
  forgot: '/admin/forgot-password',
  reset: '/admin/reset-password',
});

function PublicLayout({ children }: { children: React.ReactNode }) {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
    document.title = 'CVision AI · ' + ((document.querySelector('.auth-card h2') ?? document.querySelector('h1'))?.textContent || 'Một CV xứng tầm');
    document.getElementById('main')?.focus();
  }, [pathname]);
  return <>{children}</>;
}

function takeGithubCallback(): GithubCallback | undefined {
  const params=new URLSearchParams(window.location.search);
  if(!params.has('code')&&!params.has('state'))return;
  const code=params.get('code'),state=params.get('state');
  window.history.replaceState(null,'',code && state ? '/cv/builder' : window.location.pathname);
  return code&&state ? {code,state} : undefined;
}
export function App() {
  const [githubCallback,setGithubCallback]=useState(takeGithubCallback);
  return <BrowserRouter><AppRoutes githubCallback={githubCallback} onCallbackDone={() => setGithubCallback(undefined)} /></BrowserRouter>;
}

function AppRoutes({ githubCallback, onCallbackDone }: {
  githubCallback?: GithubCallback;
  onCallbackDone: () => void;
}) {
  const location = useLocation();
  const go = useNavigate();
  const path = location.pathname.replace(/\/+$/, '').toLowerCase() || '/';
  const admin = path === '/admin' || path.startsWith('/admin/');
  const screen: AuthScreen | undefined = admin ? matchRoutes(adminAuth, path)?.[0].route.value : matchRoutes(auth, path)?.[0].route.value;
  const view: WorkspaceView | undefined = matchRoutes(workspace, path)?.[0].route.value;
  const demo = matchRoutes(demos, path)?.[0].route.value;
  const authSession = useSession();
  const accountAccess = useAccountAccess(authSession?.user.id);
  const [checking, setChecking] = useState(true);
  const [sessionNotice, setSessionNotice] = useState('');
  const [loggingOut, setLoggingOut] = useState(false);
  async function restoreSession() {
    setChecking(true); setSessionNotice('');
    try { await apiClient.refresh(); }
    catch (error) {
      if (!(error instanceof ApiError) || (error.status !== 401 && error.status !== 400)) {
        setSessionNotice(error instanceof Error ? error.message : 'Không thể kiểm tra phiên.');
      }
    } finally { setChecking(false); }
  }
  useEffect(() => {
    if (apiClient.getSession()) setChecking(false);
    else void restoreSession();
  }, []);

  async function logout() {
    setLoggingOut(true);
    try { await apiClient.logout(); setSessionNotice(''); }
    catch (error) { setSessionNotice(`Đã thoát trên trình duyệt; chưa xác nhận thu hồi phiên máy chủ. ${error instanceof Error ? error.message : ''}`); }
    finally {
      onCallbackDone();
      void go(admin ? '/admin/login' : '/', { replace: true });
      setLoggingOut(false);
    }
  }

  if (demo) return <WorkspaceLayout key="demo" view={demo} logout={() => go('/', { replace: true })}
    loggingOut={false} onCallbackDone={onCallbackDone} />;
  if (!admin && !view && !screen && path !== '/') return <PublicLayout>
    <main id="main" tabIndex={-1} className="session-status panel">
      <h1>404 · Không tìm thấy trang</h1><Link to="/">Về trang chủ</Link>
    </main>
  </PublicLayout>;
  if (checking || loggingOut) return <main className="session-status panel" aria-busy="true">
    <p role="status">{loggingOut ? 'Đang đăng xuất…' : 'Đang kiểm tra phiên đăng nhập…'}</p>
  </main>;

  const user = authSession?.user;
  if (!user) {
    if (path === '/') return <PublicLayout>
      <a className="skip-link" href="#main">Đến nội dung chính</a>
      {sessionNotice && <div className="panel session-status"><p role="alert">{sessionNotice}</p>
        <button className="button secondary" onClick={() => void restoreSession()}>Kiểm tra lại kết nối</button></div>}
      <LandingPage onStart={() => go('/login')} onDemo={() => go('/demo')} />
    </PublicLayout>;
    if (!screen) return <Navigate replace to={admin ? '/admin/login' : '/login'} state={{ from: path }} />;
    return <PublicLayout>
      <AuthPanel screen={screen} admin={admin}
        setScreen={next => go(admin ? '/admin' + authPaths[next] : authPaths[next], { state: location.state })}
        onDemo={() => go('/demo')} onBack={() => go('/')} onAuthenticated={() => setSessionNotice('')} />
      {sessionNotice && <p className="session-status" role="alert">{sessionNotice}</p>}
    </PublicLayout>;
  }

  if (accountAccess.status === 'checking') return <AccessGate pending onLogout={logout} />;
  if (accountAccess.status === 'error') return <AccessGate message={accountAccess.message} onRetry={accountAccess.retry} onLogout={logout} />;
  if (accountAccess.status === 'denied' || (accountAccess.status === 'user' && admin))
    return <AccessGate denied onLogout={logout}
      onWorkspace={accountAccess.status === 'user' ? () => go('/dashboard', { replace: true }) : undefined} />;

  const from: unknown = location.state?.from;
  if (accountAccess.status === 'admin') {
    if (!admin || screen) {
      const target = (admin && adminNavigation.find(item => item.path === from)?.path) || '/admin';
      return <Navigate replace to={target} />;
    }
    return <AdminLayout key={user.id} user={user} path={path} onNavigate={go}
      onLogout={logout} loggingOut={loggingOut} onAccessDenied={accountAccess.deny} />;
  }
  if (!view) {
    const target = screen && workspace.find(route => route.path === from)?.path;
    return <Navigate replace to={target || '/dashboard'} />;
  }
  return <WorkspaceLayout key={user.id} user={user} view={view} logout={logout} loggingOut={loggingOut}
    githubCallback={githubCallback} onCallbackDone={onCallbackDone} />;
}
