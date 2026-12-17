import { CheckCircle2, FileClock, FileText, LoaderCircle, UploadCloud } from 'lucide-react';
import { useState } from 'react';
import type { SavedCv } from './api';

const date = (value: string) => {
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf()) ? 'Ngày không xác định' : parsed.toLocaleDateString('vi-VN', { dateStyle: 'medium' });
};

export function CvSourceChooser({
  items, loading, error, selectedName, disabled, onSelect, onNew,
}: {
  items: SavedCv[];
  loading: boolean;
  error: string;
  selectedName: string;
  disabled: boolean;
  onSelect: (item: SavedCv) => void;
  onNew: () => void;
}) {
  const [showAll, setShowAll] = useState(false);
  const visibleItems = showAll ? items : items.slice(0, 3);

  return <section className="cv-source-chooser" aria-label="Chọn nguồn CV">
    <div className="cv-source-heading">
      <div><span className="eyebrow">NGUỒN HỒ SƠ</span><h3>Chọn CV để đối chiếu</h3></div>
      <span className="caption">Dữ liệu chỉ thuộc tài khoản của bạn</span>
    </div>
    <div className="cv-source-tabs" role="tablist" aria-label="Nguồn CV">
      <button type="button" role="tab" aria-selected={!selectedName} disabled={disabled} onClick={onNew}>
        <UploadCloud size={17} /> Tải CV mới
      </button>
      <span className="cv-source-or">hoặc</span>
      <span className="cv-source-saved-label" role="presentation"><FileClock size={17} /> CV đã lưu</span>
    </div>
    {loading && <p className="cv-source-status" role="status"><LoaderCircle className="parser-spinner" size={16} /> Đang tải CV đã lưu…</p>}
    {error && <p className="match-error" role="alert">{error}</p>}
    {!loading && !error && !items.length && <p className="cv-source-empty">Chưa có CV đã lưu. Bạn có thể tải tệp mới ngay bên dưới.</p>}
    {!loading && !error && items.length > 0 && <>
      <div className="cv-saved-grid">
      {visibleItems.map(item => <button type="button" className={`cv-saved-card ${selectedName === item.filename ? 'is-selected' : ''}`}
        key={item.cvId} disabled={disabled || item.state !== 'COMPLETED'} onClick={() => onSelect(item)}>
        <span className="cv-saved-icon" aria-hidden="true"><FileText size={20} /><small>PDF</small></span>
        <span className="cv-saved-copy"><strong>{item.filename}</strong><small>{date(item.createdAt)} · {item.state === 'COMPLETED' ? 'Đã trích xuất' : 'Chưa sẵn sàng'}</small></span>
        {selectedName === item.filename ? <CheckCircle2 className="cv-saved-check" size={18} /> : <span className="cv-saved-action">Chọn</span>}
      </button>)}
      </div>
      {items.length > 3 && <button type="button" className="cv-saved-more" aria-expanded={showAll} disabled={disabled}
        onClick={() => setShowAll(value => !value)}>{showAll ? 'Thu gọn' : `Xem thêm (${items.length - 3})`}</button>}
    </>}
  </section>;
}
