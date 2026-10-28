import { BriefcaseBusiness, GraduationCap, Layers3, Code2, Download, FileJson } from 'lucide-react';

function items(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> =>
    item !== null && typeof item === 'object' && !Array.isArray(item)) : [];
}
function text(value: unknown): string { return typeof value === 'string' ? value : ''; }

export function ParsedCvSummary({ data, filename }: { data: Record<string, unknown>; filename: string }) {
  const skills = Array.isArray(data.skills) ? data.skills.filter((skill): skill is string => typeof skill === 'string') : [];
  const education = items(data.education);
  const experience = items(data.experience);
  const projects = items(data.projects);
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url; link.download = `${filename.replace(/\.[^.]+$/, '') || 'cv'}-du-lieu.json`;
    link.style.display = 'none'; document.body.append(link);
    try { link.click(); } finally { link.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000); }
  }
  return <div className="cv-summary">
    <div className="cv-summary-heading"><div><span className="eyebrow">NỘI DUNG ĐÃ TRÍCH XUẤT</span>
      <h2>CV của bạn, rõ ràng hơn.</h2><p>Kiểm tra thông tin dưới đây trước khi sử dụng.</p></div>
      <button className="button secondary" onClick={download}><Download size={16} /> Tải JSON</button>
    </div>
    <div className="cv-result-metrics">
      {[{ name: 'Kỹ năng', count: skills.length, icon: Code2 }, { name: 'Kinh nghiệm', count: experience.length, icon: BriefcaseBusiness },
        { name: 'Dự án', count: projects.length, icon: Layers3 }].map(({ name, count, icon: Icon }) =>
          <div key={name}><Icon size={20} aria-hidden="true" /><strong>{count}</strong><span>{name}</span></div>)}
    </div>
    <section className="cv-result-section"><h3><Code2 size={18} /> Kỹ năng được ghi nhận</h3>
      {skills.length ? <div className="cv-skill-tags">{skills.map((skill, index) => <span key={`${skill}-${index}`}>{skill}</span>)}</div>
        : <p>Chưa có kỹ năng trong dữ liệu trích xuất.</p>}
    </section>
    <div className="cv-result-grid">
      <section className="cv-result-section"><h3><GraduationCap size={18} /> Học vấn</h3>
        {education.length ? education.map((item, index) => <article key={index}><strong>{text(item.school) || 'Chưa có tên trường'}</strong>
          <p>{text(item.degree)}{typeof item.year === 'number' ? ` · ${item.year}` : ''}</p></article>) : <p>Chưa có học vấn trong dữ liệu trích xuất.</p>}
      </section>
      <section className="cv-result-section"><h3><BriefcaseBusiness size={18} /> Kinh nghiệm</h3>
        {experience.length ? experience.map((item, index) => <article key={index}><strong>{text(item.role) || 'Chưa có tên vị trí'}</strong>
          <p>{text(item.company)}</p>{text(item.description) && <p>{text(item.description)}</p>}</article>) : <p>Chưa có kinh nghiệm trong dữ liệu trích xuất.</p>}
      </section>
    </div>
    <section className="cv-result-section"><h3><Layers3 size={18} /> Dự án</h3>
      {projects.length ? projects.map((item, index) => <article key={index}><strong>{text(item.name) || 'Chưa có tên dự án'}</strong>
        <p>{text(item.description)}</p></article>) : <p>Chưa có dự án trong dữ liệu trích xuất.</p>}
    </section>
    <details className="cv-json-details"><summary><FileJson size={18} /> Xem JSON đầy đủ <span>Thông tin chi tiết</span></summary>
      <pre className="parser-json" tabIndex={0} aria-label="Dữ liệu JSON trích xuất">{JSON.stringify(data, null, 2)}</pre>
    </details>
  </div>;
}
