import { useState } from 'react';
import { Check, ArrowLeft, ArrowRight, FileText } from 'lucide-react';
export function ReviewPanel({
  hasJd,
  cvText,
  jdText,
  onChange,
  onBack,
  onConfirm,
}: {
  hasJd: boolean;
  cvText: string;
  jdText: string;
  onChange: (kind: 'cv' | 'jd', value: string) => void;
  onBack: () => void;
  onConfirm: (target: string) => void;
}) {
  const [confirmed, setConfirmed] = useState(false);
  const [target, setTarget] = useState('');
  return (
    <section className="panel review-panel">
      <div className="panel-title">
        <span className="icon-tile">
          <FileText size={22} />
        </span>
        <div>
          <h2>Kiểm tra trước khi phân tích</h2>
          <p>
            Nội dung dưới đây là hồ sơ mẫu, không trích xuất từ tệp của bạn.
          </p>
        </div>
      </div>
      <div className="review-grid">
        <label>
          Nội dung CV <span className="badge neutral">Tiếng Việt · v1</span>
          <textarea
            value={cvText}
            onChange={(e) => {
              setConfirmed(false);
              onChange('cv', e.target.value);
            }}
            rows={12}
          />
        </label>
        {hasJd && (
          <label>
            Yêu cầu JD <span className="badge neutral">Tiếng Việt · v1</span>
            <textarea
              value={jdText}
              onChange={(e) => {
                setConfirmed(false);
                onChange('jd', e.target.value);
              }}
              rows={12}
            />
          </label>
        )}
      </div>
      {!hasJd && (
        <label className="target-field">
          Vị trí mục tiêu{' '}
          <select
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            required
          >
            <option value="">Chọn vị trí để xác nhận</option>
            <option>Frontend Intern</option>
            <option>Backend Intern</option>
            <option>QA Intern</option>
          </select>
          <small>
            Các vị trí minh họa, chưa phải danh mục nghề chính thức.
          </small>
        </label>
      )}
      <label className="checkbox-label">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
        />
        <span>
          Tôi đã kiểm tra nội dung{' '}
          {hasJd ? 'CV và yêu cầu JD mẫu' : 'CV mẫu và vị trí mục tiêu'}.
        </span>
      </label>
      <div className="panel-actions">
        <button className="button secondary" onClick={onBack}>
          <ArrowLeft size={16} /> Quay lại tài liệu
        </button>
        <button
          className="button"
          disabled={
            !confirmed ||
            (!hasJd && !target) ||
            !cvText.trim() ||
            (hasJd && !jdText.trim())
          }
          onClick={() => onConfirm(hasJd ? 'Frontend Intern' : target)}
        >
          <Check size={16} /> Phân tích mẫu <ArrowRight size={16} />
        </button>
      </div>
    </section>
  );
}
