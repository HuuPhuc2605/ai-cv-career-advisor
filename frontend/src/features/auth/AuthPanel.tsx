import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ArrowLeft, ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { Brand } from '../../shared/ui/Brand';
import { ThemeToggle } from '../../shared/ui/ThemeToggle';
import { authApi, responseMessage } from './api';

export type AuthScreen = 'login' | 'register' | 'otp' | 'forgot' | 'reset';
export function AuthPanel({ screen, setScreen, onDemo, onBack, onAuthenticated, admin = false }: { screen: AuthScreen; setScreen: (next: AuthScreen) => void; onDemo: () => void; onBack: () => void; onAuthenticated: () => void; admin?: boolean }) {
  const [email, setEmail] = useState('');
  const nextMessage = useRef('');
  const [visible, setVisible] = useState(false);
  const [message, setMessage] = useState('');
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState(false);
  const titles: Record<AuthScreen, string> = { login: 'Chào mừng bạn trở lại.', register: 'Bước tiến mới bắt đầu ở đây.', otp: 'Kiểm tra email của bạn.', forgot: 'Tìm lại quyền truy cập.', reset: 'Tạo mật khẩu mới.' };
  useEffect(() => {
    setMessage(nextMessage.current);
    nextMessage.current = '';
    setFailed(false);
    setVisible(false);
  }, [screen]);
  function change(next: AuthScreen, notice = '') {
    nextMessage.current = notice;
    setScreen(next);
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const password = String(data.get('password') || '');
    if ((screen === 'register' || screen === 'reset') && password !== data.get('confirm')) { setFailed(true); setMessage('Mật khẩu xác nhận chưa khớp.'); return; }
    setPending(true); setMessage(''); setFailed(false);
    try {
      if (screen === 'login') { await authApi.login(email, password); form.reset(); onAuthenticated(); }
      else if (screen === 'register') { const result = await authApi.register(email, password, String(data.get('fullName'))); change('otp', responseMessage(result)); }
      else if (screen === 'forgot') { const result = await authApi.forgot(email); change('reset', responseMessage(result)); }
      else if (screen === 'otp') { const result = await authApi.verify(email, String(data.get('otp'))); change('login', responseMessage(result)); }
      else { const result = await authApi.reset(email, String(data.get('otp')), password); change('login', responseMessage(result)); }
    } catch (error) { setFailed(true); setMessage(error instanceof Error ? error.message : 'Không thể hoàn tất yêu cầu.'); }
    finally { setPending(false); }
  }
  async function resend() {
    setPending(true); setFailed(false); setMessage('');
    try { setMessage(responseMessage(screen === 'otp' ? await authApi.resend(email) : await authApi.forgot(email))); }
    catch (error) { setFailed(true); setMessage(error instanceof Error ? error.message : 'Không thể gửi lại mã.'); }
    finally { setPending(false); }
  }
  return <div className={`auth-layout ${admin ? 'admin-auth-layout' : ''}`}>
    <aside className="auth-story">
      <Brand />
      {admin ? <div><span className="eyebrow">TRUNG TÂM QUẢN TRỊ</span><h1>Một góc nhìn chung.<br/><em>Vận hành có kiểm soát.</em></h1><p>Quản lý tài khoản, kiểm duyệt nguồn tham chiếu và theo dõi hoạt động hệ thống.</p><div className="auth-quote"><ShieldCheck size={24}/><span>Dành cho tài khoản được cấp quyền quản trị.</span></div></div>
        : <div><span className="eyebrow">BƯỚC TIẾN TIẾP THEO</span><h1>Để kinh nghiệm<br />kể đúng câu chuyện<br /><em>của bạn.</em></h1><p>Một người đồng hành giúp bạn hiểu CV, nhìn rõ cơ hội và tự tin cho bước tiếp theo.</p><div className="auth-quote"><ShieldCheck size={24} /><span>Bạn kiểm soát mọi chỉnh sửa.<br />Bản gốc luôn được giữ nguyên.</span></div></div>}
      <small>{admin ? 'CVision AI · Không gian quản trị' : 'CVision AI · Viết rõ hơn. Tiến xa hơn.'}</small>
    </aside>
    <main className="auth-form-area">
      <div className="auth-topbar"><button className="link-button back-link" disabled={pending} onClick={onBack}><ArrowLeft size={16} /> Về trang chủ</button><ThemeToggle inline /></div>
      <div className="auth-card">
        <span className="badge">{admin ? 'QUẢN TRỊ CVISION AI' : 'TÀI KHOẢN CVISION AI'}</span><h2>{admin && screen === 'login' ? 'Đăng nhập quản trị.' : titles[screen]}</h2>
        <p>{screen === 'otp' || screen === 'reset' ? 'Nhập mã được gửi đến email của bạn.' : admin ? 'Sử dụng tài khoản đã được cấp quyền Admin.' : 'Cùng tiếp tục hoàn thiện hồ sơ của bạn.'}</p>
        <form key={screen} onSubmit={(event) => void submit(event)} aria-busy={pending}>
          <fieldset disabled={pending} className="form-fields">
            {screen === 'register' && <label>Họ và tên<input name="fullName" autoComplete="name" required maxLength={120} placeholder="Tên của bạn" /></label>}
            <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} placeholder="ban@example.com" /></label>
            {(screen === 'otp' || screen === 'reset') && <label>Mã OTP<input name="otp" inputMode="numeric" pattern="[0-9]{6,10}" minLength={6} maxLength={10} autoComplete="one-time-code" required placeholder="Nhập mã trong email" /><small>Mã và thời hạn theo email bạn nhận. Kiểm tra cả thư mục spam.</small></label>}
            {(screen === 'login' || screen === 'register' || screen === 'reset') && <label>{screen === 'reset' ? 'Mật khẩu mới' : 'Mật khẩu'}<div className="password-field"><input name="password" type={visible ? 'text' : 'password'} minLength={screen === 'login' ? undefined : 8} maxLength={128} autoComplete={screen === 'login' ? 'current-password' : 'new-password'} required placeholder="Nhập mật khẩu" /><button type="button" className="icon-button" onClick={() => setVisible(!visible)} aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}>{visible ? <EyeOff size={17} /> : <Eye size={17} />}</button></div></label>}
            {(screen === 'register' || screen === 'reset') && <label>Xác nhận mật khẩu<input name="confirm" type="password" autoComplete="new-password" required minLength={8} maxLength={128} /></label>}
            {screen === 'login' && <button className="link-button forgot-link" type="button" onClick={() => change('forgot')}>Quên mật khẩu?</button>}
            {message && <p className="form-message" role={failed ? 'alert' : 'status'}>{message}</p>}
            <button className="button full" type="submit">{pending ? 'Đang xử lý…' : screen === 'login' ? 'Đăng nhập' : screen === 'register' ? 'Tạo tài khoản' : screen === 'forgot' ? 'Gửi mã khôi phục' : screen === 'otp' ? 'Xác minh email' : 'Đặt lại mật khẩu'}<ArrowRight size={17} /></button>
          </fieldset>
        </form>
        {(screen === 'otp' || screen === 'reset') && <button className="link-button" disabled={pending} onClick={() => void resend()}>Gửi lại mã</button>}
        <div className="auth-switch">{screen === 'login' ? admin ? <p className="caption">Chưa được cấp quyền? Liên hệ quản trị viên đang phụ trách hệ thống.</p> : <>Chưa có tài khoản? <button className="link-button" disabled={pending} onClick={() => change('register')}>Đăng ký</button><br /><button className="link-button" disabled={pending} onClick={() => change('otp')}>Đã có mã xác minh email?</button></> : <button className="link-button" disabled={pending} onClick={() => change('login')}>Quay lại đăng nhập</button>}</div>
        {!admin && <><div className="demo-divider"><span>KHÁM PHÁ TRƯỚC</span></div>
        <button className="button secondary full" disabled={pending} onClick={onDemo}>Mở workspace demo <ArrowRight size={17} /></button>
        <p className="caption auth-note">Workspace demo dùng dữ liệu mẫu; đăng ký và đăng nhập ở trên dùng tài khoản thật.</p></>}
      </div>
    </main>
  </div>;
}
