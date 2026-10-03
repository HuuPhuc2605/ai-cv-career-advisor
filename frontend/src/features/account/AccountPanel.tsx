import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ShieldCheck, Trash2, Check } from 'lucide-react';
import type { AccountUser } from '../../shared/api/client';
import { accountApi } from './api';

export function AccountPanel({ onDelete, user, onUserChange }: { onDelete: () => void; user?: AccountUser; onUserChange: (user: AccountUser) => void }) {
  const [fullName, setFullName] = useState(user?.fullName || 'Ứng viên mẫu');
  const [consent, setConsent] = useState(false);
  const [loaded, setLoaded] = useState(!user);
  const [pending, setPending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState('');
  const [failed, setFailed] = useState(false);
  const [retryLoad, setRetryLoad] = useState(0);
  useEffect(() => {
    if (!user) return;
    let active = true;
    setLoaded(false); setNotice(''); setFailed(false);
    Promise.all([accountApi.profile(), accountApi.consent()]).then(([profile, saved]) => {
      if (active) { setFullName(profile.fullName); setConsent(saved.granted); setLoaded(true); onUserChange(profile); }
    }).catch((error: unknown) => { if (active) { setFailed(true); setNotice(error instanceof Error ? error.message : 'Không thể tải tài khoản.'); } });
    return () => { active = false; };
  }, [user?.id, retryLoad, onUserChange]);
  async function run(action: () => Promise<void>) {
    setPending(true); setNotice(''); setFailed(false);
    try { await action(); } catch (error) { setFailed(true); setNotice(error instanceof Error ? error.message : 'Không thể lưu thay đổi.'); }
    finally { setPending(false); }
  }
  function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    if (data.get('newPassword') !== data.get('confirm')) { setFailed(true); setNotice('Mật khẩu xác nhận chưa khớp.'); return; }
    void run(async () => { await accountApi.password(String(data.get('currentPassword')), String(data.get('newPassword'))); form.reset(); setNotice('Đã đổi mật khẩu.'); });
  }
  return <div className="account-grid">
    <section className="panel">
      <div className="panel-title"><span className="icon-tile"><ShieldCheck size={22} /></span><div><h2>Quyền kiểm soát thuộc về bạn</h2><p>{user ? 'Hồ sơ và lựa chọn được lưu trong tài khoản của bạn.' : 'Tài khoản mẫu, thay đổi chỉ trong phiên demo.'}</p></div></div>
      {!loaded && !notice && <p role="status">Đang tải tài khoản…</p>}
      {!loaded && notice && <button className="button secondary" onClick={() => setRetryLoad((value) => value + 1)}>Tải lại tài khoản</button>}
      <form onSubmit={(event) => { event.preventDefault(); void run(async () => { if (user) onUserChange(await accountApi.update(fullName)); setNotice(user ? 'Đã lưu hồ sơ.' : 'Đã cập nhật tên mẫu trong phiên demo.'); }); }}>
        <fieldset className="form-fields" disabled={pending || !loaded}>
          <label>Họ và tên<input value={fullName} onChange={(event) => setFullName(event.target.value)} required maxLength={120} /></label>
          <label>Email<input value={user?.email || 'demo@example.com'} readOnly /></label>
          <button className="button secondary" type="submit"><Check size={16} /> {pending ? 'Đang lưu…' : 'Lưu hồ sơ'}</button>
        </fieldset>
      </form>
      <hr /><h3>Đóng góp dữ liệu huấn luyện</h3><p>Đồng ý riêng, không bắt buộc khi tải CV. Dữ liệu cần được ẩn danh trước khi sử dụng.</p>
      <label className="checkbox-label"><input type="checkbox" checked={consent} disabled={pending || !loaded} onChange={(event) => setConsent(event.target.checked)} /><span>Tôi đồng ý cho sử dụng dữ liệu đã ẩn danh để huấn luyện.</span></label>
      <button className="button secondary" disabled={pending || !loaded} onClick={() => void run(async () => { if (user) setConsent((await accountApi.saveConsent(consent)).granted); setNotice(user ? 'Đã lưu lựa chọn huấn luyện.' : 'Đã lưu lựa chọn mẫu trong phiên demo.'); })}><Check size={16} /> Lưu lựa chọn</button>
      {user && <><hr /><h3>Đổi mật khẩu</h3><form onSubmit={changePassword}><fieldset className="form-fields" disabled={pending || !loaded}><label>Mật khẩu hiện tại<input name="currentPassword" type="password" autoComplete="current-password" required maxLength={128} /></label><label>Mật khẩu mới<input name="newPassword" type="password" autoComplete="new-password" required minLength={8} maxLength={128} /></label><label>Xác nhận mật khẩu mới<input name="confirm" type="password" autoComplete="new-password" required minLength={8} maxLength={128} /></label><button className="button secondary" type="submit">Đổi mật khẩu</button></fieldset></form></>}
      {notice && <p role={failed ? 'alert' : 'status'} className="form-message">{notice}</p>}
    </section>
    <section className="panel danger-panel"><Trash2 size={24} /><h2>Đặt lại dữ liệu demo</h2><p>Chỉ đặt lại hồ sơ mẫu, kết quả và hội thoại trong phiên hiện tại. Tài khoản và consent đã lưu không bị xóa.</p>
      {confirming ? <div className="delete-confirm" role="group" aria-label="Xác nhận đặt lại demo"><strong>Đặt lại phiên mẫu đang có?</strong><div className="row"><button className="button secondary" onClick={() => setConfirming(false)}>Hủy</button><button className="button danger" onClick={onDelete}>Đặt lại demo</button></div></div> : <button className="button secondary danger-text" onClick={() => setConfirming(true)}><Trash2 size={16} /> Đặt lại phiên mẫu</button>}
    </section>
  </div>;
}
