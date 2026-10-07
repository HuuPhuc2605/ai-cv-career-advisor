import { useId, useState } from 'react';
import {
  FileText,
  UploadCloud,
  X,
  ShieldCheck,
  ArrowRight,
  Info,
} from 'lucide-react';
import { inferMode, validateDocument } from '../../shared/lib/document-rules';

export type SelectedDocument = {
  name: string;
  valid: boolean;
  error: string | null;
};
type Props = {
  cv: SelectedDocument | null;
  jd: SelectedDocument | null;
  onSelect: (kind: 'cv' | 'jd', document: SelectedDocument | null) => void;
  onContinue: () => void;
  onSample: () => void;
};
function DropField({
  kind,
  document,
  onSelect,
}: {
  kind: 'cv' | 'jd';
  document: SelectedDocument | null;
  onSelect: Props['onSelect'];
}) {
  const id = useId();
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState('');
  function select(files: FileList | null) {
    if (!files?.length) return;
    if (files.length !== 1) {
      setError('Chọn một tệp cho mỗi vùng tải lên.');
      return;
    }
    const file = files[0];
    const message = validateDocument(file);
    setError('');
    onSelect(kind, { name: file.name, valid: !message, error: message });
  }
  return (
    <div className="upload-field">
      <div className="field-heading">
        <span>{kind === 'cv' ? 'CV của bạn' : 'Mô tả công việc (JD)'}</span>
        <span className="caption">
          {kind === 'cv' ? 'Bắt buộc' : 'Tùy chọn'}
        </span>
      </div>
      <div
        className={`drop-field ${dragging ? 'dragging' : ''} ${document && !document.valid ? 'invalid' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          select(e.dataTransfer.files);
        }}
      >
        {document ? (
          <>
            <FileText size={27} aria-hidden="true" />
            <strong className="file-name">{document.name}</strong>
            <span className="caption">
              {document.valid
                ? 'Đã chọn · Chỉ giữ thông tin tệp trong demo'
                : document.error}
            </span>
            <button
              className="icon-button remove-file"
              aria-label={`Bỏ ${kind.toUpperCase()}`}
              onClick={() => {
                onSelect(kind, null);
                setError('');
              }}
            >
              <X size={17} />
            </button>
          </>
        ) : (
          <>
            <UploadCloud size={28} aria-hidden="true" />
            <strong>Kéo-thả {kind.toUpperCase()} vào đây</strong>
            <span className="caption">
              hoặc{' '}
              <label htmlFor={id} className="file-link">
                chọn tệp từ thiết bị
              </label>
            </span>
            <span className="caption tiny">PDF, DOCX · Tối đa 10 MB</span>
          </>
        )}
        <input
          id={id}
          className="sr-only"
          type="file"
          accept=".pdf,.docx"
          aria-label={`Chọn ${kind.toUpperCase()}`}
          onChange={(e) => {
            select(e.target.files);
            e.target.value = '';
          }}
        />
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {document?.error && (
        <p className="error" role="alert">
          {document.error} Hãy thay tệp hoặc bỏ tệp này.
        </p>
      )}
    </div>
  );
}
export function UploadPanel(props: Props) {
  const [error, setError] = useState('');
  const mode = inferMode(Boolean(props.jd));
  return (
    <section className="panel upload-panel">
      <div className="panel-title">
        <span className="icon-tile">
          <UploadCloud size={22} />
        </span>
        <div>
          <h2>Thêm tài liệu của bạn</h2>
          <p>Bắt đầu từ những gì bạn đã có.</p>
        </div>
        <span className="badge">BƯỚC 01</span>
      </div>
      <div className="upload-grid">
        <DropField kind="cv" document={props.cv} onSelect={props.onSelect} />
        <DropField kind="jd" document={props.jd} onSelect={props.onSelect} />
      </div>
      <div className="mode-notice">
        <Info size={18} aria-hidden="true" />
        <div>
          <strong>
            {mode === 'specific_jd'
              ? 'Đối chiếu JD của bạn'
              : 'Phân tích theo vị trí mục tiêu'}
          </strong>
          <p>
            {mode === 'specific_jd'
              ? 'JD là nguồn yêu cầu chính. JD lỗi cần được sửa hoặc bỏ trước khi tiếp tục.'
              : 'Không có JD? AI sẽ đối chiếu với danh mục kỹ năng và JD mẫu đã duyệt.'}
          </p>
        </div>
      </div>
      <div className="panel-actions">
        <span className="caption">
          <ShieldCheck size={15} /> Tệp không được gửi lên máy chủ trong demo
        </span>
        <button
          className="button"
          onClick={() => {
            if (!props.cv?.valid || props.jd?.valid === false) {
              setError(
                'Cần CV hợp lệ và sửa hoặc bỏ JD lỗi trước khi tiếp tục.',
              );
              return;
            }
            setError('');
            props.onContinue();
          }}
        >
          Kiểm tra nội dung <ArrowRight size={17} />
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="sample-link">
        Chưa có hồ sơ sẵn?{' '}
        <button className="link-button" onClick={props.onSample}>
          Thử với CV & JD mẫu <ArrowRight size={13} />
        </button>
      </div>
    </section>
  );
}
