import { useState } from 'react';
import { Check, X, FileDown, Undo2, Info } from 'lucide-react';
type Suggestion = {
  id: string;
  section: string;
  original: string;
  proposed: string;
  reason: string;
  source: string;
};
export function EditorPanel({
  suggestions,
  revision,
}: {
  suggestions: Suggestion[];
  revision: number;
}) {
  const [decisions, setDecisions] = useState<
    Record<string, 'accepted' | 'rejected'>
  >({});
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState('');
  const done = suggestions.every((item) => decisions[item.id]);
  function decide(id: string, status: 'accepted' | 'rejected' | null) {
    setSaved(false);
    setNotice('');
    setDecisions((old) => {
      const next = { ...old };
      if (status) next[id] = status;
      else delete next[id];
      return next;
    });
  }
  return (
    <>
      <div className="editor-banner">
        <Info size={18} />
        <span>
          Đề xuất minh họa từ hồ sơ mẫu · Bản gốc được giữ nguyên · Đầu vào v
          {revision}
        </span>
      </div>
      <div className="compare-head">
        <span>CV GỐC</span>
        <span>ĐỀ XUẤT TỐI ƯU</span>
      </div>
      {suggestions.map((item) => (
        <section className="panel suggestion" key={item.id}>
          <div className="suggestion-title">
            <h3>{item.section}</h3>
            <span
              className={`status-tag ${decisions[item.id] === 'accepted' ? 'green' : 'gray'}`}
            >
              {decisions[item.id] === 'accepted'
                ? 'Đã duyệt mẫu'
                : decisions[item.id] === 'rejected'
                  ? 'Giữ nguyên'
                  : 'Chờ bạn duyệt'}
            </span>
          </div>
          <div className="compare-text">
            <p className="original">{item.original}</p>
            <p
              className={
                decisions[item.id] === 'rejected' ? 'original' : 'proposed'
              }
            >
              {decisions[item.id] === 'rejected'
                ? item.original
                : item.proposed}
            </p>
          </div>
          <div className="suggestion-reason">
            <strong>Vì sao chỉnh sửa?</strong>
            <p>{item.reason}</p>
            <span className="caption">Dẫn chứng: {item.source}</span>
          </div>
          <div className="decision-actions">
            {decisions[item.id] ? (
              <button
                className="button secondary"
                onClick={() => decide(item.id, null)}
              >
                <Undo2 size={15} /> Hoàn tác
              </button>
            ) : (
              <>
                <button
                  className="button secondary"
                  onClick={() => decide(item.id, 'rejected')}
                >
                  <X size={15} /> Giữ nguyên
                </button>
                <button
                  className="button"
                  onClick={() => decide(item.id, 'accepted')}
                >
                  <Check size={15} /> Duyệt đề xuất
                </button>
              </>
            )}
          </div>
        </section>
      ))}
      <div className="panel editor-save">
        <div>
          <strong>
            {Object.keys(decisions).length}/{suggestions.length} đề xuất đã xem
            lại
          </strong>
          <p className="caption">
            Lưu chỉ minh họa trong bộ nhớ, không ghi lên máy chủ.
          </p>
        </div>
        <div className="row">
          <button
            className="button secondary"
            disabled={!done}
            onClick={() => {
              setSaved(true);
              setNotice(
                'Đã tạo trạng thái phiên bản mẫu trong bộ nhớ. Tải lại trang sẽ đặt lại demo.',
              );
            }}
          >
            Lưu phiên bản mẫu
          </button>
          <button
            className="button"
            disabled={!saved}
            onClick={() => {
              setNotice(
                'Mở hộp thoại in để chọn “Lưu dưới dạng PDF”. Đây là bản mẫu, không phải dịch vụ xuất PDF backend.',
              );
              window.print();
            }}
          >
            <FileDown size={16} /> Xuất bản mẫu
          </button>
        </div>
      </div>
      {notice && (
        <p className="form-message" role="status">
          {notice}
        </p>
      )}
      <div className="print-cv">
        <h1>ỨNG VIÊN MẪU</h1>
        <p>Frontend Intern · Phiên bản mẫu v{revision}</p>
        {suggestions.map((item) => (
          <section key={item.id}>
            <h2>{item.section}</h2>
            <p>
              {decisions[item.id] === 'accepted'
                ? item.proposed
                : item.original}
            </p>
          </section>
        ))}
      </div>
    </>
  );
}
