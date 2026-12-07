import { CheckCircle2, AlertCircle, MinusCircle, Quote, Info, Lightbulb, MessageCircle } from 'lucide-react';
import { useState, type CSSProperties } from 'react';
import type { Career, Gap, MatchResult, Outcome, RequirementResult } from './contracts';

const outcomes = { met: { label: 'Có bằng chứng đáp ứng', icon: CheckCircle2, tone: 'green' }, partial: { label: 'Bằng chứng chưa đủ', icon: AlertCircle, tone: 'amber' }, not_evidenced: { label: 'Chưa thấy bằng chứng', icon: MinusCircle, tone: 'neutral' } };
const category: Record<string, string> = { skills: 'Kỹ năng', experience: 'Kinh nghiệm', education: 'Học vấn', other: 'Tiêu chí khác' };
const gapLabels: Record<Gap, string> = { missing_part: 'Còn thiếu', years_short: 'Chưa đủ số năm', in_progress: 'Đang học hoặc dự định',
  degree_mismatch: 'Bằng cấp chưa khớp', level_unverifiable: 'Chưa xác minh được mức độ', condition_unverifiable: 'Cần bạn tự kiểm tra',
  related_only: 'Chỉ có nội dung gần nghĩa', not_found: 'Chưa tìm thấy trong CV' };
const explainedVersions = ['verified-evidence-v2', 'condition-evidence-v3', 'condition-evidence-v3.0.1', 'condition-evidence-v3.0.2', 'condition-evidence-v3.0.3', 'condition-evidence-v3.1'];
// Icon-font glyphs (Unicode private use area) from PDF extraction render as empty boxes.
const glyphs = /[\uE000-\uF8FF]/g;
const shown = (quote: string) => quote.replace(glyphs, '').replace(/\s{2,}/g, ' ').trim();
/** Draft question for the Advisor about one unmet requirement; the user reviews it before sending. */
export function advisorQuestion(r: RequirementResult): string {
  const status = r.gap && r.gap !== 'not_found' ? `${gapLabels[r.gap]}${r.gapDetail ? `: ${r.gapDetail}` : ''}` : outcomes[r.outcome].label;
  return `Yêu cầu "${r.description}" trong kết quả đối chiếu đang ở mức "${status}". `
    + 'Dựa trên CV và kết quả đối chiếu này, mình nên bổ sung hoặc diễn đạt lại gì trong CV (chỉ từ kinh nghiệm thật của mình), '
    + 'và nếu thật sự chưa có thì nên học hoặc làm gì để đáp ứng?';
}
/** Unmet mandatory requirements first, then other unmet ones, then met; JD order within each group. */
export function byPriority(requirements: RequirementResult[]): RequirementResult[] {
  const rank = (r: RequirementResult) => r.outcome === 'met' ? 2 : r.mandatory ? 0 : 1;
  return requirements.map((r, index) => ({ r, index })).sort((a, b) => rank(a.r) - rank(b.r) || a.index - b.index).map(x => x.r);
}
export function sourceLink(uri: string): string | null {
  try { const url = new URL(uri); return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : null; } catch { return null; }
}
export function ReferenceInfo({ reference }: { reference: Career }) {
  const link = sourceLink(reference.sourceUri);
  return <div className="match-reference-info"><p><strong>{reference.sourceKind === 'sample_jd' ? 'JD mẫu tham chiếu' : 'Danh mục nghề đã duyệt'}</strong> · Phiên bản {reference.version}{reference.language !== 'unknown' && <> · {reference.language.toUpperCase()}</>}</p>
    <p>Ngày thu thập: {Number.isNaN(Date.parse(reference.collectedAt)) ? 'Chưa rõ' : new Date(reference.collectedAt).toLocaleDateString('vi-VN')}
      {link && <> · <a href={link} target="_blank" rel="noopener noreferrer">Xem nguồn tiêu chí</a></>}</p>
    {reference.sourceKind === 'sample_jd' && <p className="caption">Yêu cầu của JD mẫu này không đại diện cho mọi vị trí cùng nghề.</p>}
  </div>;
}
export function MatchingResults({ result, target, reference, onAsk }: { result: MatchResult; target: string; reference?: Career;
  onAsk?: (requirement: RequirementResult) => void }) {
  const [filter, setFilter] = useState<Outcome | 'all'>('all');
  const [limit, setLimit] = useState(5);
  const list = byPriority(result.requirements).filter(r => filter === 'all' || r.outcome === filter);
  const metCount = result.requirements.filter(r => r.outcome === 'met').length;
  return <section className="match-results" aria-label="Kết quả đối chiếu">
    <div className="panel match-score-panel"><div><span className="eyebrow">KẾT QUẢ ĐỐI CHIẾU</span><h2>{target}</h2>
      <p className="match-summary"><strong>{metCount}/{result.requirements.length}</strong> yêu cầu có bằng chứng đáp ứng
        {result.mandatoryGaps.length > 0 && <> · <strong>{result.mandatoryGaps.length}</strong> yêu cầu bắt buộc còn thiếu</>}</p>
      <p>Đối chiếu trên bản CV và tiêu chí bạn đã xác nhận.</p>{reference && <ReferenceInfo reference={reference} />}</div>
      <div className="match-score" style={{ '--score-angle': `${Math.max(0, Math.min(100, result.score)) * 3.6}deg` } as CSSProperties}>
        <div className="match-score-ring"><strong>{result.score.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}<span>/100</span></strong></div><p>Điểm theo tiêu chí</p></div>
      <p className="match-score-disclaimer"><Info size={17} /> Điểm phản ánh rubric của hệ thống, không phải xác suất được tuyển.</p></div>
    {explainedVersions.includes(result.scoreVersion) && <p className="match-scoring-note"><Info size={16} /> Chỉ tiêu chí có bằng chứng đáp ứng mới được cộng điểm. Xem lý do ở từng yêu cầu bên dưới.</p>}
    <div className="match-outcome-counts">{(Object.keys(outcomes) as Outcome[]).map(outcome => { const item = outcomes[outcome]; const Icon = item.icon;
      return <button className={`panel match-outcome ${item.tone}`} key={outcome} aria-pressed={filter === outcome}
        onClick={() => { setFilter(previous => previous === outcome ? 'all' : outcome); setLimit(5); }}>
        <Icon size={21} /><strong>{result.requirements.filter(r => r.outcome === outcome).length}</strong><span>{item.label}</span></button>;
    })}</div>
    {result.mandatoryGaps.length > 0 && <div className="match-warning"><AlertCircle size={18} /><div><strong>{result.mandatoryGaps.length} yêu cầu bắt buộc cần bổ sung bằng chứng</strong>
      <p>“Chưa thấy bằng chứng” không có nghĩa là bạn không có kỹ năng. Kiểm tra hồ sơ và bổ sung thông tin thật nếu cần.</p></div></div>}
    <div className="match-result-toolbar"><h2>Từng yêu cầu, từng dẫn chứng</h2><label>Lọc kết quả<select value={filter} onChange={e => { setFilter(e.target.value as Outcome | 'all'); setLimit(5); }}>
      <option value="all">Tất cả yêu cầu</option>{(Object.keys(outcomes) as Outcome[]).map(o => <option value={o} key={o}>{outcomes[o].label}</option>)}</select></label></div>
    {!list.length && <p className="panel match-empty">Không có yêu cầu trong nhóm này.</p>}
    {list.length > 0 && <p className="caption">Hiển thị {Math.min(limit, list.length)}/{list.length} yêu cầu, ưu tiên yêu cầu bắt buộc chưa đạt. Điểm được tính trên toàn bộ tiêu chí.</p>}
    {list.slice(0, limit).map(r => { const item = outcomes[r.outcome]; const Icon = item.icon; return <article className={`panel match-requirement outcome-${item.tone}`} key={r.id}>
      <div className="match-requirement-top"><span className={`badge ${item.tone}`}><Icon size={15} /> {item.label}</span><span className="caption">{category[r.category] || 'Tiêu chí khác'} · {r.mandatory ? 'Bắt buộc' : 'Tham khảo'}</span></div>
      <h3>{r.description}</h3>
      {r.gap && r.gap !== 'not_found' && r.outcome !== 'met' && <p className="match-gap"><AlertCircle size={16} aria-hidden="true" /><span><strong>{gapLabels[r.gap]}</strong>{r.gapDetail && <>: {r.gapDetail}</>}</span></p>}
      {r.outcome === 'met' && r.basis === 'implied' && <p className="match-basis"><Lightbulb size={16} aria-hidden="true" /><span><strong>Suy ra từ CV</strong>{r.basisDetail ? <>: {r.basisDetail}</> : <>, CV không ghi nguyên văn yêu cầu này</>}</span></p>}
      <p>{r.reason}</p>
      {!r.gap && r.verificationStatus === 'unsupported' && <p className="caption">Hệ thống chưa hỗ trợ xác minh đầy đủ điều kiện này. Cần kiểm tra thủ công.</p>}
      {r.evidence.length > 0 ? <div className={`match-evidence${r.evidenceKind === 'related' ? ' related' : ''}`}>
        <h4><Quote size={16} /> {r.evidenceKind === 'related' ? 'Đoạn có thể liên quan (chưa xác minh)' : 'Dẫn chứng trong CV'}</h4>
        {r.evidenceKind === 'related' && <p className="caption">Hệ thống chỉ thấy nội dung gần nghĩa; đây không phải bằng chứng đáp ứng.</p>}
        {r.evidence.map((e, i) => <blockquote key={i}>{shown(e.quote)}</blockquote>)}</div>
        : <p className="caption">Chưa tìm thấy đoạn CV làm bằng chứng cho yêu cầu này.</p>}
      {onAsk && r.outcome !== 'met' && <button type="button" className="button secondary match-ask" onClick={() => onAsk(r)}>
        <MessageCircle size={16} aria-hidden="true" /> Hỏi Tư vấn AI cách bổ sung</button>}
      <details><summary>Nguồn yêu cầu {reference?.sourceKind === 'sample_jd' ? 'trong JD mẫu' : reference ? 'trong danh mục tham chiếu' : 'trong JD'}</summary>
        {r.jdEvidence.map((e, i) => <blockquote key={i}>{shown(e.quote)}</blockquote>)}</details>
    </article>; })}
    {list.length > limit && <button className="button secondary" onClick={() => setLimit(count => count + 5)}>Xem thêm 5 yêu cầu</button>}
    <details className="panel match-policy"><summary>Lưu ý về cách đánh giá</summary>
      {Object.entries(result.categoryScores).map(([key, score]) => <p key={key}>{category[key] || key}: {score.toLocaleString('vi-VN')} / 100</p>)}
      {result.warnings.map((w, i) => <p key={i}>{w}</p>)}<p className="caption">Tiêu chí chấm điểm: {result.scoreVersion}</p></details>
  </section>;
}
