import { FileText, UploadCloud, X, CheckCircle2, LoaderCircle, ArrowRight, RefreshCw, BriefcaseBusiness } from 'lucide-react';
import type { DocumentInput } from './useDocumentInput';

export function DocumentCard({ input, locked, slot, hideExtract = false }: { input: DocumentInput; locked: boolean; slot?: number; hideExtract?: boolean }) {
  const title = input.role === 'cv' ? 'CV của bạn' : slot ? `JD tuyển dụng ${slot}` : 'JD tuyển dụng';
  const working = input.busy || input.polling;
  const disabled = working || locked;
  return <section className={`panel match-document-card ${input.name ? 'has-file' : ''} ${input.confirmed ? 'is-confirmed' : ''}`} aria-label={title}>
    <div className="match-card-heading"><span className="match-document-icon">{input.role === 'cv' ? <FileText size={22} /> : <BriefcaseBusiness size={22} />}</span><div><h2>{title}</h2>
      <span className="caption">{input.role === 'cv' ? 'Bắt buộc · Hồ sơ ứng tuyển' : 'Tùy chọn · Vị trí cụ thể'}</span></div>
      {input.confirmed && <span className="badge green"><CheckCircle2 size={14} /> Đã xác nhận</span>}</div>
    <label className={`match-dropzone ${disabled ? 'is-disabled' : ''}`} htmlFor={`matching-${input.role}-${slot || 'primary'}`}
      onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); if (!disabled) {
        if (event.dataTransfer.files.length === 1) input.select(event.dataTransfer.files[0]);
      } }}>
      <span className="match-drop-icon">{input.name ? <FileText size={25} /> : <UploadCloud size={27} />}</span><strong>{input.name || `Thả ${input.role.toUpperCase()} vào đây`}</strong>
      <span>{input.name ? 'PDF / DOCX · Tối đa 10 MB' : 'PDF hoặc DOCX · Tối đa 10 MB'}</span>
      <span className="button secondary match-file-trigger">{input.name ? 'Đổi tệp' : `Chọn tệp ${input.role.toUpperCase()}`} <ArrowRight size={14} /></span>
      <input id={`matching-${input.role}-${slot || 'primary'}`} aria-label={`Chọn ${input.role.toUpperCase()}${slot ? ` ${slot}` : ''} để đối chiếu`} type="file" accept=".pdf,.docx" disabled={disabled}
        onChange={event => { input.select(event.target.files?.[0] || null); event.target.value = ''; }} />
    </label>
    <div className="match-document-actions">
      {input.file && !input.data && !hideExtract && <button className="button primary" disabled={disabled} onClick={() => void input.extract()}>
        {working ? <LoaderCircle className="parser-spinner" size={16} /> : <ArrowRight size={16} />}
        {working ? 'Đang xử lý…' : input.terminal ? `Trích xuất lại ${input.role.toUpperCase()}` : `Trích xuất ${input.role.toUpperCase()}`}</button>}
      {input.taskId && !input.data && !working && !input.terminal && <button className="button secondary" disabled={locked} onClick={input.resume}><RefreshCw size={16} /> Kiểm tra kết quả</button>}
      {input.name && <button className="button plain" disabled={disabled} onClick={() => input.select(null)}><X size={16} /> Bỏ {input.role.toUpperCase()}</button>}
    </div>
    {working && <div className="match-progress" aria-label={`Tiến độ trích xuất ${title}`}>
      <div className="match-progress-heading"><span>{input.progress == null ? 'Đang xử lý tệp này' : `Đã trích xuất ${input.progress}%`}</span>{input.progress != null && <strong>{input.progress}%</strong>}</div>
      <div className={`match-progress-track ${input.progress == null ? 'is-indeterminate' : ''}`} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={input.progress ?? undefined}>
        <span style={input.progress == null ? undefined : { width: `${input.progress}%` }} />
      </div>
    </div>}
    <p className={`caption match-document-status ${working ? 'is-working' : ''}`} role="status" aria-live="polite">{working && <LoaderCircle className="parser-spinner" size={15} />}{input.status}</p>
    {input.error && <p className="match-error" role="alert">{input.error}</p>}
  </section>;
}
