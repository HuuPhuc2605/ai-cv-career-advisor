import { LoaderCircle, ShieldCheck } from 'lucide-react';
import { Brand } from './Brand';
import { ThemeToggle } from './ThemeToggle';

export function AccessGate({ pending, denied, message, onRetry, onLogout, onWorkspace }: {
  pending?: boolean; denied?: boolean; message?: string; onRetry?: () => void; onLogout: () => void; onWorkspace?: () => void;
}) {
  return <div className="access-gate"><header><Brand /><ThemeToggle inline /></header><main className="panel" aria-busy={pending}>
    {pending ? <LoaderCircle className="parser-spinner" size={32}/> : <ShieldCheck size={32}/>}
    <h1>{pending ? 'Đang kiểm tra quyền truy cập…' : denied ? 'Không có quyền quản trị' : 'Chưa kiểm tra được quyền truy cập'}</h1>
    <p role={pending ? 'status' : 'alert'}>{pending ? 'Đang mở không gian làm việc phù hợp với tài khoản của bạn.' : denied
      ? 'Tài khoản không có quyền truy cập khu vực này hoặc quyền vừa bị thu hồi.' : message || 'Máy chủ tạm thời chưa phản hồi. Bạn có thể kiểm tra lại.'}</p>
    <div className="admin-actions">{onRetry && <button className="button" onClick={onRetry}>Kiểm tra lại quyền</button>}
      {onWorkspace && <button className="button" onClick={onWorkspace}>Về không gian CV</button>}
      {!pending && <button className="button secondary" onClick={onLogout}>Đăng xuất</button>}</div>
  </main></div>;
}
