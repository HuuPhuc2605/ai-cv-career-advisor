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
import { WorkspacePage } from '../pages/WorkspacePage';
import type { WorkspaceView } from '../pages/WorkspacePage';
import { useLocation, useNavigate } from 'react-router-dom';
import { apiClient, type AccountUser } from '../shared/api/client';
import { ChatBubble } from '../features/chat/ChatBubble';
import type { GithubCallback } from '../features/cv-builder/api';
import { demoNavigation, userNavigation } from './navigation/workspace-navigation';

const MOBILE_WORKSPACE_QUERY = '(max-width: 900px)';

import { demoPaths, workspacePaths } from './navigation/paths';

export function WorkspaceLayout({ user, view, logout, loggingOut, githubCallback, onCallbackDone }: {
  user?: AccountUser;
  view: WorkspaceView;
  logout: () => void;
  loggingOut: boolean;
  githubCallback?: GithubCallback;
  onCallbackDone: () => void;
}) {
  const go = useNavigate();
  const { pathname } = useLocation();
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
  useEffect(() => {
    setMenu(false);
    window.scrollTo(0, 0);
    document.title = user ? 'CVision AI · Không gian CV' : 'CVision AI · Không gian trải nghiệm';
    document.getElementById('main')?.focus();
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const main = document.getElementById('main');
    if (!main) return;
    const animation = animate(main, {
      opacity: [0.45, 1],
      translateY: [8, 0],
      duration: 420,
      easing: 'cubicBezier(.22, 1, .36, 1)',
    });
    return () => { animation.pause(); };
  }, [pathname, user?.id]);

  function navigate(next: WorkspaceView) {
    const path = user ? workspacePaths[next] : demoPaths[next];
    if (path && path !== pathname) void go(path);
    setMenu(false);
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
            onClick={() => user ? navigate('home') : go('/')}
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
          <WorkspacePage view={view} onView={navigate} user={user} onUserChange={apiClient.updateUser} githubCallback={githubCallback} onGithubCallbackDone={onCallbackDone} />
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
