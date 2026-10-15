import { CheckCircle2, Plus, Trash2, ShieldCheck, LoaderCircle } from 'lucide-react';
import type { DocumentInput } from './useDocumentInput';
import type { ReviewDocument } from './contracts';
import { useEffect, useState } from 'react';

const value = (item: unknown) => typeof item === 'string' ? item : typeof item === 'number' ? String(item) : '';
export function DocumentReview({ input, locked }: { input: DocumentInput; locked: boolean }) {
  const [sections, setSections] = useState<Record<string, boolean>>({});
  const [requirementLimit, setRequirementLimit] = useState(3);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(!input.confirmed);
  useEffect(() => { setReviewOpen(!input.confirmed); }, [input.confirmed]);
  const doc = input.data;
  if (!doc) return null;
  const disabled = input.busy || input.pendingSave || locked;
  const citationSources = doc.sourceSegments.filter(source => source.text.trim());
  function change(next: ReviewDocument) { input.change(next); }
  const role = input.role.toUpperCase();
  return <section className="panel match-review" aria-label={`Kiểm tra ${role}`}>
    <div className="match-review-heading"><ShieldCheck size={18} /><h3>{input.confirmed ? 'Nội dung đã được xác nhận' : 'Kiểm tra nội dung trích xuất'}</h3><span className="caption">{role}</span></div>
    <details className="match-review-body" open={reviewOpen} onToggle={event => setReviewOpen(event.currentTarget.open)}>
    <summary>{input.confirmed ? `Xem và chỉnh sửa ${role}` : `Kiểm tra nội dung ${role}`}</summary>
    <p className="caption">Kiểm tra với bản gốc và chỉnh sửa nếu cần. Chỉ giữ thông tin đúng với hồ sơ của bạn.</p>
    <label className="match-field">Kỹ năng trong {role}<textarea aria-label={`Kỹ năng trong ${role}`} rows={3} disabled={disabled}
      value={doc.skills.join('\n')} onChange={event => change({ ...doc, skills: event.target.value.split('\n') })} />
      <small>Mỗi dòng một kỹ năng.</small></label>
    {input.role === 'cv' && (['experience', 'projects', 'education'] as const).map(section => <details className="match-review-section" key={section}
      onToggle={event => { const open = event.currentTarget.open; setSections(previous => ({ ...previous, [section]: open })); }}>
      <summary>{section === 'experience' ? 'Kinh nghiệm' : section === 'projects' ? 'Dự án' : 'Học vấn'} ({doc[section].length}) · Xem và chỉnh sửa</summary>
      {sections[section] && <>
      {!doc[section].length && <p className="caption">Chưa có thông tin được trích xuất ở mục này.</p>}
      {doc[section].map((row, index) => <fieldset className="match-review-row" key={index} disabled={disabled}>
        <legend>{section === 'experience' ? `Kinh nghiệm ${index + 1}` : section === 'projects' ? `Dự án ${index + 1}` : `Học vấn ${index + 1}`}</legend>
        {(section === 'experience' ? ['company', 'role', 'description'] : section === 'projects' ? ['name', 'description'] : ['school', 'degree']).map(field =>
          <label className="match-field" key={field}>{({ company: 'Đơn vị', role: 'Vai trò', description: 'Mô tả', name: 'Tên dự án', school: 'Trường', degree: 'Bằng cấp' } as Record<string, string>)[field]}
            <textarea rows={field === 'description' ? 2 : 1} value={value(row[field])} onChange={event => change({ ...doc,
              [section]: doc[section].map((item, i) => i === index ? { ...item, [field]: event.target.value } : item) })} /></label>)}
      </fieldset>)}
    </>}
    </details>)}
    {input.role === 'jd' && <div className="match-review-section"><h3>Yêu cầu dùng để đối chiếu</h3>
      {!doc.requirements.length && <p className="match-empty">JD chưa có yêu cầu có dẫn chứng. Thêm yêu cầu từ nội dung gốc trước khi xác nhận.</p>}
      <p className="caption">Hiển thị {Math.min(requirementLimit, doc.requirements.length)}/{doc.requirements.length} yêu cầu. Các yêu cầu còn lại vẫn được dùng để đối chiếu.</p>
      {doc.requirements.slice(0, requirementLimit).map((q, index) => <fieldset className="match-review-row" key={index} disabled={disabled}>
        <legend>Yêu cầu {index + 1}</legend><details><summary>{q.description || 'Nhập nội dung yêu cầu'} · Chỉnh sửa và xem nguồn</summary>
        <label className="match-field">Nội dung yêu cầu<textarea rows={2} value={q.description}
          onChange={event => change({ ...doc, requirements: doc.requirements.map((item, i) => i === index ? { ...item, description: event.target.value } : item) })} /></label>
        <label className="match-field">Đoạn nguồn trong JD<select value={q.evidence[0]?.sourceId || ''} onChange={event => {
          const source = doc.sourceSegments.find(s => s.sourceId === event.target.value);
          if (source) change({ ...doc, requirements: doc.requirements.map((item, i) => i === index ? { ...item, evidence: [{ sourceId: source.sourceId, quote: source.text.slice(0, 3000) }] } : item) });
        }}>{citationSources.map(s => <option value={s.sourceId} key={s.sourceId}>Đoạn {doc.sourceSegments.indexOf(s) + 1} · {s.text.slice(0, 65)}</option>)}</select></label>
        {q.evidence.map((e, i) => <blockquote key={i}>{e.quote}</blockquote>)}
        <button className="button plain" aria-label={`Bỏ yêu cầu ${index + 1}`} onClick={() => change({ ...doc, requirements: doc.requirements.filter((_, i) => i !== index) })}><Trash2 size={15} /> Bỏ yêu cầu</button>
        </details>
      </fieldset>)}
      {doc.requirements.length > requirementLimit && <button className="button plain" onClick={() => setRequirementLimit(limit => limit + 3)}>Xem thêm yêu cầu JD</button>}
      <button className="button secondary" disabled={disabled || !citationSources.length || doc.requirements.length >= 100} onClick={() => {
        const source = citationSources[0];
        if (!source) return;
        setRequirementLimit(doc.requirements.length + 1);
        change({ ...doc, requirements: [...doc.requirements, { description: '', evidence: [{ sourceId: source.sourceId, quote: source.text.slice(0, 3000) }] }] });
      }}><Plus size={16} /> Thêm yêu cầu từ JD</button>
    </div>}
    <details className="match-sources" onToggle={event => setSourcesOpen(event.currentTarget.open)}><summary>Nội dung gốc đã trích xuất ({doc.sourceSegments.length} đoạn)</summary>
      {sourcesOpen && doc.sourceSegments.map((s, i) => <div key={s.sourceId}><strong>Đoạn {i + 1}</strong><p>{s.text}</p></div>)}</details>
    {doc.warnings.length > 0 && <div className="match-warning"><strong>Lưu ý từ trích xuất</strong>{doc.warnings.map((w, i) => <p key={i}>{w}</p>)}</div>}
    </details>
    <div className="match-confirm"><button className="button primary" disabled={input.busy || locked || input.confirmed} onClick={() => void input.confirm()}>
      {input.busy ? <LoaderCircle className="parser-spinner" size={17} /> : <CheckCircle2 size={17} />}
      {input.confirmed ? `${role} đã xác nhận` : `Xác nhận nội dung ${role}`}</button>
      {input.pendingSave && <p className="caption">Chưa xác định được trạng thái lưu. Bấm xác nhận lại trước khi sửa tiếp.</p>}
      {input.error && <p className="match-error" role="alert">{input.error}</p>}
    </div>
  </section>;
}
