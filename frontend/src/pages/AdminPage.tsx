import { useEffect, useRef, useState } from 'react';
import { ChevronRight, LogOut, Menu, ShieldCheck, X } from 'lucide-react';
import { animate } from 'animejs';
import { AdminPanel } from '../features/admin/AdminPanel';
import { adminNavigation } from '../features/admin/navigation';
import { Brand } from '../shared/ui/Brand';
import { ThemeToggle } from '../shared/ui/ThemeToggle';
import type { AccountUser } from '../shared/api/client';

export function AdminPage({ user, path, onNavigate, onLogout, loggingOut, onAccessDenied }: {
  user: AccountUser; path: string; onNavigate: (path: string) => void; onLogout: () => void; loggingOut: boolean; onAccessDenied: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const [busy, setBusy] = useState(false);
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 900px)').matches);
  const sidebar = useRef<HTMLElement>(null), trigger = useRef<HTMLButtonElement>(null);
  const scrollPositions = useRef(new Map<string, number>());
  const section = adminNavigation.find(item => item.path === path.replace(/\/$/, ''));
  const initial = (user.fullName || user.email).slice(0, 1).toUpperCase();
  useEffect(() => {
    const query = window.matchMedia('(max-width: 900px)');
    const changed = () => { setMobile(query.matches); if (!query.matches) setMenu(false); };
    query.addEventListener('change', changed);
    return () => query.removeEventListener('change', changed);
  }, []);
  useEffect(() => {
    setMenu(false); setBusy(false);
    document.title = `CVision AI · Quản trị · ${section?.label || 'Không tìm thấy trang'}`;
    const frame = requestAnimationFrame(() => {
      document.getElementById('admin-main')?.focus({ preventScroll: true });
      window.scrollTo(0, scrollPositions.current.get(path) || 0);
    });
    return () => { cancelAnimationFrame(frame); scrollPositions.current.set(path, window.scrollY); };
  }, [path, section?.label]);
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const main = document.getElementById('admin-main');
    if (!main) return;
    const animation = animate(main, {
      opacity: [0.45, 1],
      translateY: [8, 0],
      duration: 420,
      easing: 'cubicBezier(.22, 1, .36, 1)',
    });
    return () => { animation.pause(); };
  }, [path]);
  useEffect(() => {
    if (!menu || !mobile) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    sidebar.current?.querySelector<HTMLButtonElement>('.admin-menu-close')?.focus();
    function keyboard(event: KeyboardEvent) {
      if (event.key === 'Escape') { event.preventDefault(); closeMenu(); }
      if (event.key === 'Tab') {
        const controls = sidebar.current?.querySelectorAll<HTMLElement>('a[href]:not([aria-disabled="true"]), button:not(:disabled)');
        if (!controls?.length) return;
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    }
    document.addEventListener('keydown', keyboard);
    return () => { document.body.style.overflow = previous; document.removeEventListener('keydown', keyboard); };
  }, [menu, mobile]);
  function closeMenu() { setMenu(false); requestAnimationFrame(() => trigger.current?.focus()); }
  return <div className="admin-shell">
    <a className="skip-link" href="#admin-main">Đến nội dung quản trị</a>
    {menu && mobile && <button className="admin-scrim" aria-label="Đóng menu quản trị" onClick={closeMenu} />}
    <aside ref={sidebar} className={`admin-sidebar ${menu ? 'is-open' : ''}`} inert={mobile && !menu}
      role={mobile && menu ? 'dialog' : undefined} aria-modal={mobile && menu ? true : undefined} aria-label="Menu quản trị">
      <div className="admin-brand-row"><a href="/admin" onClick={event => { event.preventDefault(); if (!busy) onNavigate('/admin'); }} aria-label="CVision AI · Tổng quan quản trị"><Brand /></a>
        <button className="icon-button admin-menu-close" aria-label="Đóng menu quản trị" onClick={closeMenu}><X size={20} /></button></div>
      <div className="admin-console-label"><ShieldCheck size={15} /> Trung tâm quản trị</div>
      <span className="admin-nav-label">ĐIỀU HÀNH</span>
      <nav aria-label="Điều hướng quản trị">{adminNavigation.map(item => <a key={item.id} href={item.path}
        aria-current={section?.id === item.id ? 'page' : undefined} aria-disabled={busy || undefined}
        onClick={event => { if (busy) { event.preventDefault(); return; } if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return; event.preventDefault(); onNavigate(item.path); }}>
        <item.icon size={19} /><span>{item.label}</span>{section?.id === item.id && <ChevronRight size={15} />}
      </a>)}</nav>
      <div className="admin-sidebar-bottom"><div className="admin-account"><span className="admin-avatar">{initial}</span><div><strong>{user.fullName || 'Quản trị viên'}</strong><small>{user.email}</small></div></div>
        <span className="admin-role-label"><ShieldCheck size={13} /> Quản trị viên</span>
        <button className="admin-logout" disabled={loggingOut} onClick={onLogout}><LogOut size={17} />{loggingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}</button></div>
    </aside>
    <div className="admin-body" inert={mobile && menu}>
      <header className="admin-header"><div className="admin-breadcrumb"><button ref={trigger} className="icon-button admin-menu-trigger" aria-label="Mở menu quản trị" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={21} /></button>
        <span>Quản trị hệ thống</span><ChevronRight size={14} /><strong>{section?.label || 'Không tìm thấy trang'}</strong></div>
        <div className="admin-header-actions"><span className="admin-session-badge"><ShieldCheck size={14} /> Phiên quản trị</span><ThemeToggle inline /></div></header>
      <main id="admin-main" className="admin-main" tabIndex={-1}>{section ? <AdminPanel key={section.id} tab={section.id} onBusyChange={setBusy} onAccessDenied={onAccessDenied} />
        : <section className="panel"><h1>Không tìm thấy trang quản trị</h1><p>Chọn một mục trong menu để tiếp tục.</p><button className="button" onClick={() => onNavigate('/admin')}>Về tổng quan</button></section>}</main>
      <footer className="admin-footer"><span>CVision AI <span aria-hidden="true">/</span> Quản trị hệ thống</span><span>Quyền truy cập được kiểm tra bởi máy chủ</span></footer>
    </div>
  </div>;
}
