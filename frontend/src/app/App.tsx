import { useEffect, useState } from 'react';
import { LayoutDashboard, ScanLine, Files, Settings2, LogOut, ArrowUpRight, Sparkles, Menu, X } from 'lucide-react';
import { Brand } from '../shared/ui/Brand';
import { AuthPanel } from '../features/auth/AuthPanel';
import { LandingPage } from '../pages/LandingPage';
import { WorkspacePage } from '../pages/WorkspacePage';
import type { WorkspaceView } from '../pages/WorkspacePage';
export function App() {
  const [screen, setScreen] = useState<'landing' | 'auth' | 'workspace'>('landing');
  const [view, setView] = useState<WorkspaceView>('home');
  const [menu, setMenu] = useState(false);
  const [session, setSession] = useState(0);
  useEffect(() => { window.scrollTo(0, 0); document.title = `CViva · ${screen === 'workspace' ? 'Workspace demo' : screen === 'auth' ? 'Đăng nhập' : 'Một CV xứng tầm'}`; document.getElementById('main')?.focus(); }, [screen, view]);
  function demo() { setSession(old => old + 1); setView('home'); setScreen('workspace'); }
  function navigate(next: WorkspaceView) { setView(next); setMenu(false); }
  function leave() { setScreen('landing'); setView('home'); setMenu(false); setSession(old => old + 1); }
  if (screen === 'landing') return <><a className="skip-link" href="#main">Đến nội dung chính</a><LandingPage onStart={() => setScreen('auth')} onDemo={demo} /></>;
  if (screen === 'auth') return <AuthPanel onDemo={demo} onBack={leave} />;
  const nav = [{ id: 'home', label: 'Tổng quan', icon: LayoutDashboard }, { id: 'analysis', label: 'Phân tích CV', icon: ScanLine }, { id: 'versions', label: 'Phiên bản CV', icon: Files }, { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 }] satisfies { id: WorkspaceView; label: string; icon: typeof Files }[];
  return <div className="app-shell"><a className="skip-link" href="#main">Đến nội dung chính</a>{menu && <button className="sidebar-scrim" aria-label="Đóng menu" onClick={() => setMenu(false)} />}<aside className={`sidebar ${menu ? 'open' : ''}`}><div className="sidebar-brand"><button className="brand-button" onClick={leave} aria-label="Về trang chủ"><Brand /></button><button className="icon-button mobile-only" aria-label="Đóng menu" onClick={() => setMenu(false)}><X size={20} /></button></div><span className="nav-caption">KHÔNG GIAN LÀM VIỆC</span><nav aria-label="Điều hướng workspace">{nav.map(item => <button key={item.id} className={view === item.id ? 'active' : ''} aria-current={view === item.id ? 'page' : undefined} onClick={() => navigate(item.id)}><item.icon size={19} /><span>{item.label}</span>{view === item.id && <span className="nav-dot" />}</button>)}</nav><div className="sidebar-tip"><span className="icon-tile"><Sparkles size={21} /></span><strong>Một CV, nhiều cơ hội.</strong><p>Làm nổi bật kinh nghiệm thật của bạn, từng dòng một.</p><button className="link-button" onClick={() => navigate('analysis')}>Bắt đầu khám phá <ArrowUpRight size={14} /></button></div><div className="sidebar-user"><span className="user-avatar">A</span><div><strong>Ứng viên mẫu</strong><small>Phiên demo</small></div><button className="icon-button" onClick={leave} aria-label="Thoát demo và xóa phiên"><LogOut size={18} /></button></div></aside><div className="workspace-body"><header className="workspace-header"><div className="row"><button className="icon-button mobile-only" aria-label="Mở menu" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={22} /></button><span>Workspace <span className="breadcrumb-divider">/</span><strong>{nav.find(item => item.id === view)?.label}</strong></span></div><div className="row"><span className="demo-badge"><span className="live-dot" /> Demo tương tác</span><span className="header-avatar">A</span></div></header><div className="demo-banner"><Sparkles size={14} /><span>Khám phá giao diện với dữ liệu mẫu. Chưa kết nối AI hoặc lưu tài liệu lên máy chủ.</span></div><main id="main" tabIndex={-1} className="workspace-main"><WorkspacePage key={session} view={view} onView={navigate} resetKey={session} /></main><footer className="workspace-footer"><span>CViva · Đồng hành cùng bước tiến của bạn.</span><span>Hỗ trợ Việt & Anh</span></footer></div></div>;
}

