import { CheckCircle2, AlertCircle, MinusCircle, Quote, Info, LoaderCircle, MessageCircle } from 'lucide-react';
import { useState, type CSSProperties } from 'react';
import type { Career, MatchResult, Outcome, RequirementResult } from './contracts';

const outcomes = { met: { label: 'Có bằng chứng đáp ứng', icon: CheckCircle2, tone: 'green' }, partial: { label: 'Bằng chứng chưa đủ', icon: AlertCircle, tone: 'amber' }, not_evidenced: { label: 'Chưa thấy bằng chứng', icon: MinusCircle, tone: 'neutral' } };
const category: Record<string, string> = { skills: 'Kỹ năng', experience: 'Kinh nghiệm', education: 'Học vấn', other: 'Tiêu chí khác' };
export type AskAdvisor = (taskId: string, requirement: RequirementResult) => Promise<void>;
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
export function MatchingResults({ result, target, reference, taskId, onAsk }: {
  result: MatchResult;
  target: string;
  reference?: Career;
  taskId?: string;
  onAsk?: AskAdvisor;
}) {
  const [filter, setFilter] = useState<Outcome | 'all'>('all');
  const [limit, setLimit] = useState(5);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState('');
  const list = result.requirements.filter(r => filter === 'all' || r.outcome === filter);
  async function askForAdvice(requirement: RequirementResult) {
    if (!onAsk || !taskId || asking) return;
    setAsking(true);
    setAskError('');
    try { await onAsk(taskId, requirement); }
    catch (error) { setAskError(error instanceof Error ? error.message : 'Không thể mở Tư vấn AI.'); }
    finally { setAsking(false); }
  }
  return <section className="match-results" aria-label="Kết quả đối chiếu">
    <div className="panel match-score-panel"><div><span className="eyebrow">KẾT QUẢ ĐỐI CHIẾU</span><h2>{target}</h2>
      <p>Đối chiếu trên bản CV và tiêu chí bạn đã xác nhận.</p>{reference && <ReferenceInfo reference={reference} />}</div>
      <div className="match-score" style={{ '--score-angle': `${Math.max(0, Math.min(100, result.score)) * 3.6}deg` } as CSSProperties}>
        <div className="match-score-ring"><strong>{result.score.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}<span>/100</span></strong></div><p>Điểm theo tiêu chí</p></div>
      <p className="match-score-disclaimer"><Info size={17} /> Điểm phản ánh rubric của hệ thống, không phải xác suất được tuyển.</p></div>
    {['verified-evidence-v2', 'condition-evidence-v3'].includes(result.scoreVersion) && <p className="match-scoring-note"><Info size={16} /> Chỉ tiêu chí có bằng chứng đáp ứng mới được cộng điểm. Xem lý do ở từng yêu cầu bên dưới.</p>}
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
    {list.length > 0 && <p className="caption">Hiển thị {Math.min(limit, list.length)}/{list.length} yêu cầu. Điểm được tính trên toàn bộ tiêu chí.</p>}
    {list.slice(0, limit).map(r => { const item = outcomes[r.outcome]; const Icon = item.icon; return <article className={`panel match-requirement outcome-${item.tone}`} key={r.id}>
      <div className="match-requirement-top"><span className={`badge ${item.tone}`}><Icon size={15} /> {item.label}</span><span className="caption">{category[r.category] || 'Tiêu chí khác'} · {r.mandatory ? 'Bắt buộc' : 'Tham khảo'}</span></div>
      <h3>{r.description}</h3><p>{r.reason}</p>
      {r.verificationStatus === 'unsupported' && <p className="caption">Hệ thống chưa hỗ trợ xác minh đầy đủ điều kiện này. Cần kiểm tra thủ công.</p>}
      {r.evidence.length > 0 ? <div className="match-evidence"><h4><Quote size={16} /> Dẫn chứng trong CV</h4>{r.evidence.map((e, i) => <blockquote key={i}>{e.quote}</blockquote>)}</div>
        : <p className="caption">Chưa tìm thấy đoạn CV làm bằng chứng cho yêu cầu này.</p>}
      {onAsk && taskId && r.outcome !== 'met' && <button type="button" className="button secondary match-ask-advisor"
        disabled={asking} onClick={() => void askForAdvice(r)}>
        {asking ? <LoaderCircle className="parser-spinner" size={17} /> : <MessageCircle size={17} />}
        Hỏi Tư vấn AI cách bổ sung
      </button>}
      <details><summary>Nguồn yêu cầu {reference?.sourceKind === 'sample_jd' ? 'trong JD mẫu' : reference ? 'trong danh mục tham chiếu' : 'trong JD'}</summary>
        {r.jdEvidence.map((e, i) => <blockquote key={i}>{e.quote}</blockquote>)}</details>
    </article>; })}
    {askError && <p className="match-error" role="alert">{askError}</p>}
    {list.length > limit && <button className="button secondary" onClick={() => setLimit(count => count + 5)}>Xem thêm 5 yêu cầu</button>}
    <details className="panel match-policy"><summary>Lưu ý về cách đánh giá</summary>
      {Object.entries(result.categoryScores).map(([key, score]) => <p key={key}>{category[key] || key}: {score.toLocaleString('vi-VN')} / 100</p>)}
      {result.warnings.map((w, i) => <p key={i}>{w}</p>)}<p className="caption">Tiêu chí chấm điểm: {result.scoreVersion}</p></details>
  </section>;
}
