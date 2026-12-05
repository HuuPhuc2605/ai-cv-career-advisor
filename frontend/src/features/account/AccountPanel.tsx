import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ShieldCheck, Check, FileCheck2, LockKeyhole, Database } from 'lucide-react';
import type { AccountUser } from '../../shared/api/client';
import { accountApi } from './api';

async function prepareAvatar(file:File):Promise<string>{
  if(!['image/jpeg','image/png'].includes(file.type)||file.size>5*1024*1024)throw new Error('Chọn ảnh PNG/JPEG tối đa 5 MB.');
  const bitmap=await createImageBitmap(file);
  try{const canvas=document.createElement('canvas');canvas.width=160;canvas.height=160;const context=canvas.getContext('2d');if(!context)throw new Error('Không thể xử lý ảnh.');const size=Math.min(bitmap.width,bitmap.height);context.drawImage(bitmap,(bitmap.width-size)/2,(bitmap.height-size)/2,size,size,0,0,160,160);const data=canvas.toDataURL('image/jpeg',.72);if(data.length>33000)throw new Error('Ảnh quá lớn sau khi xử lý.');return data;}finally{bitmap.close();}
}

export function AccountPanel({ user, onUserChange }: { user?: AccountUser; onUserChange: (user: AccountUser) => void }) {
  const [fullName, setFullName] = useState(user?.fullName || 'Ứng viên mẫu');
  const [avatarData, setAvatarData] = useState(user?.avatarData || '');
  const [consent, setConsent] = useState(false);
  const [accountTab, setAccountTab] = useState<'profile'|'policies'>('profile');
  const [policiesRead, setPoliciesRead] = useState(false);
  const [loaded, setLoaded] = useState(!user);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [failed, setFailed] = useState(false);
  const [retryLoad, setRetryLoad] = useState(0);
  useEffect(() => {
    if (!user) return;
    let active = true;
    setLoaded(false); setNotice(''); setFailed(false);
    Promise.all([accountApi.profile(), accountApi.consent()]).then(([profile, saved]) => {
      if (active) { setFullName(profile.fullName); setAvatarData(profile.avatarData || ''); setConsent(saved.granted); setLoaded(true); onUserChange(profile); }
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
  return <div className="account-workspace">
    <div className="account-tabs" role="tablist" aria-label="Tài khoản và dữ liệu">
      <button role="tab" aria-selected={accountTab==='profile'} className={accountTab==='profile'?'active':''} onClick={()=>setAccountTab('profile')}><ShieldCheck size={17}/> Hồ sơ tài khoản</button>
      <button role="tab" aria-selected={accountTab==='policies'} className={accountTab==='policies'?'active':''} onClick={()=>setAccountTab('policies')}><FileCheck2 size={17}/> Chính sách & dữ liệu</button>
    </div>
    <div className="account-grid">
    <section className="panel" hidden={accountTab!=='profile'}>
      <div className="panel-title"><span className="icon-tile"><ShieldCheck size={22} /></span><div><h2>Thông tin hồ sơ</h2><p>{user ? 'Thay đổi được lưu trong tài khoản.' : 'Thay đổi chỉ trong phiên demo.'}</p></div></div>
      {!loaded && !notice && <p role="status">Đang tải tài khoản…</p>}
      {!loaded && notice && <button className="button secondary" onClick={() => setRetryLoad((value) => value + 1)}>Tải lại tài khoản</button>}
      <div className="account-avatar-editor"><div className="account-avatar-preview">{avatarData?<img src={avatarData} alt="Ảnh đại diện"/>:fullName.slice(0,1).toUpperCase()}</div><div><strong>Ảnh đại diện</strong><label className="button secondary account-avatar-file">Chọn ảnh<input type="file" accept="image/png,image/jpeg" disabled={pending||!loaded} onChange={event=>{const file=event.target.files?.[0];event.target.value='';if(file)void run(async()=>{const data=await prepareAvatar(file);if(user)onUserChange(await accountApi.updateAvatar(data));setAvatarData(data);setNotice('Đã cập nhật ảnh đại diện.');});}}/></label><small>PNG/JPEG, tối đa 5 MB.</small></div></div>
      <form onSubmit={(event) => { event.preventDefault(); void run(async () => { if (user) onUserChange(await accountApi.update(fullName)); setNotice(user ? 'Đã lưu hồ sơ.' : 'Đã cập nhật tên mẫu trong phiên demo.'); }); }}>
        <fieldset className="form-fields" disabled={pending || !loaded}>
          <label>Họ và tên<input value={fullName} onChange={(event) => setFullName(event.target.value)} required maxLength={120} /></label>
          <label>Email<input value={user?.email || 'demo@example.com'} readOnly /></label>
          <button className="button secondary" type="submit"><Check size={16} /> {pending ? 'Đang lưu…' : 'Lưu hồ sơ'}</button>
        </fieldset>
      </form>
      <hr /><h3>Quyền riêng tư</h3><p>Cho phép dùng dữ liệu đã ẩn danh để cải thiện hệ thống.</p>
      <label className="checkbox-label"><input type="checkbox" checked={consent} disabled={pending || !loaded} onChange={(event) => setConsent(event.target.checked)} /><span>Cho phép sử dụng dữ liệu ẩn danh.</span></label>
      <button className="button secondary" disabled={pending || !loaded} onClick={() => void run(async () => { if (user) setConsent((await accountApi.saveConsent(consent)).granted); setNotice(user ? 'Đã lưu lựa chọn huấn luyện.' : 'Đã lưu lựa chọn mẫu trong phiên demo.'); })}><Check size={16} /> Lưu lựa chọn</button>
      {user && <><hr /><h3>Đổi mật khẩu</h3><form onSubmit={changePassword}><fieldset className="form-fields" disabled={pending || !loaded}><label>Mật khẩu hiện tại<input name="currentPassword" type="password" autoComplete="current-password" required maxLength={128} /></label><label>Mật khẩu mới<input name="newPassword" type="password" autoComplete="new-password" required minLength={8} maxLength={128} /></label><label>Xác nhận mật khẩu mới<input name="confirm" type="password" autoComplete="new-password" required minLength={8} maxLength={128} /></label><button className="button secondary" type="submit">Đổi mật khẩu</button></fieldset></form></>}
      {notice && <p role={failed ? 'alert' : 'status'} className="form-message">{notice}</p>}
    </section>
    {accountTab==='policies' && <section className="account-policy-grid">
      <article className="panel account-policy-card"><span className="icon-tile"><LockKeyhole size={22}/></span><h2>Quyền riêng tư</h2><p>Dữ liệu CV, JD, bằng chứng GitHub và lịch sử tư vấn chỉ được hiển thị trong tài khoản của bạn. Hệ thống không đưa dữ liệu vào URL hoặc bộ nhớ trình duyệt lâu dài.</p><details><summary>Xem chính sách chi tiết</summary><p>Bạn có thể xem, chỉnh sửa hoặc xóa các tài liệu và lượt xử lý đã lưu trong khu vực lịch sử. Các thao tác xóa cần được xác nhận trước khi thực hiện.</p></details></article>
      <article className="panel account-policy-card"><span className="icon-tile"><Database size={22}/></span><h2>Dữ liệu dùng cho AI</h2><p>Chỉ dữ liệu cần thiết cho thao tác bạn yêu cầu mới được gửi tới dịch vụ xử lý tương ứng. Lựa chọn dữ liệu ẩn danh được quản lý riêng và mặc định tắt.</p><details><summary>Xem cách kiểm soát dữ liệu</summary><p>Bạn có thể thay đổi lựa chọn sử dụng dữ liệu trong tab Hồ sơ tài khoản. Việc tắt lựa chọn không xóa lịch sử đã lưu; hãy dùng chức năng xóa lịch sử khi cần.</p></details></article>
      <article className="panel account-policy-card account-policy-review"><h2>Duyệt chính sách</h2><p>Hãy xác nhận bạn đã đọc các nguyên tắc trên để tiếp tục sử dụng các tính năng lưu trữ và tư vấn.</p><label className="checkbox-label"><input type="checkbox" checked={policiesRead} onChange={event=>setPoliciesRead(event.target.checked)}/><span>Tôi đã đọc và hiểu chính sách quyền riêng tư và dữ liệu.</span></label><p className="caption"><ShieldCheck size={15}/> Trạng thái duyệt chỉ áp dụng cho phiên giao diện hiện tại.</p></article>
    </section>}
    </div>
  </div>;
}
