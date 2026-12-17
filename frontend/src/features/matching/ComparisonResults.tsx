import { useEffect, useMemo, useState } from 'react';
import { AlertCircle, LoaderCircle, Trophy } from 'lucide-react';
import type { Career, ComparisonItem, ComparisonResponse } from './contracts';
import { MatchingResults, ReferenceInfo } from './MatchingResults';
import type { AskAdvisor } from './MatchingResults';
import { careerLabel } from './career-labels';

function scoreLabel(score: number | null) {
  return score == null ? 'Đang chờ' : `${score.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}/100`;
}

function itemStatus(item: ComparisonItem) {
  if (item.state === 'COMPLETED') return 'Đã chấm';
  if (item.state === 'FAILED' || item.state === 'CANCELLED') return 'Không hoàn tất';
  return 'Đang xử lý';
}

function targetLabel(item: ComparisonItem) {
  return item.targetType === 'career' ? careerLabel(item.target) : item.target;
}

export function ComparisonResults({ comparison, careers, onAsk }: {
  comparison: ComparisonResponse;
  careers: Career[];
  onAsk?: AskAdvisor;
}) {
  const [activeId, setActiveId] = useState('');
  const careerByReference = useMemo(() => new Map(careers.map(career => [career.referenceId, career])), [careers]);
  const rankedItems = comparison.state === 'RUNNING'
    ? [...comparison.items].sort((a, b) => a.selectionOrder - b.selectionOrder)
    : comparison.items;
  const items = comparison.mode === 'all_careers' ? rankedItems.slice(0, 5) : rankedItems;
  useEffect(() => {
    if (!items.some(item => item.itemId === activeId)) setActiveId(items.find(item => item.result)?.itemId || items[0]?.itemId || '');
  }, [activeId, items]);
  const active = items.find(item => item.itemId === activeId) || items[0];
  if (!active) return null;
  const activeCareer = active.referenceId ? careerByReference.get(active.referenceId) : undefined;
  const completed = comparison.completedCount;
  const total = comparison.selectedTotal;
  return <section className="comparison-results" aria-label="Kết quả so sánh nhiều mục tiêu">
    <div className="comparison-summary panel">
      <div className="comparison-summary-heading"><div><span className="eyebrow">BẢNG XẾP HẠNG CƠ HỘI</span>
        <h2>{comparison.mode === 'all_careers' ? 'Top nghề phù hợp với CV' : 'Các mục tiêu theo độ phù hợp'}</h2>
        <p>{comparison.state === 'RUNNING' ? `Đã hoàn tất ${completed}/${total} mục tiêu. Bạn có thể mở từng kết quả ngay khi sẵn sàng.` : comparison.partial ? 'Một số mục tiêu không hoàn tất; các kết quả hợp lệ vẫn được giữ lại.' : 'Các mục tiêu đã được xếp theo điểm phù hợp chính thức.'}</p></div>
        <div className="comparison-progress" aria-live="polite"><strong>{completed}/{total}</strong><span>mục tiêu hoàn tất · {total ? Math.round((completed / total) * 100) : 0}%</span><div className="comparison-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={total ? Math.round((completed / total) * 100) : 0}><span style={{ width: `${total ? Math.round((completed / total) * 100) : 0}%` }} /></div></div></div>
      <div className="comparison-rank-grid" role="tablist" aria-label="Xếp hạng mục tiêu">
        {items.map((item, index) => <button key={item.itemId} role="tab" aria-selected={item.itemId === active.itemId}
          aria-controls={`comparison-panel-${item.itemId}`} className={`comparison-rank-card ${item.itemId === active.itemId ? 'is-active' : ''} ${item.state === 'FAILED' || item.state === 'CANCELLED' ? 'is-failed' : ''}`}
          onClick={() => setActiveId(item.itemId)}>
          <span className="comparison-rank-number">{comparison.state === 'RUNNING' ? `#${index + 1}` : item.result ? `#${index + 1}` : '—'}</span>
          <span className="comparison-rank-copy"><strong>{targetLabel(item)}</strong><small>{itemStatus(item)}{item.errorCode ? ` · ${item.errorCode}` : ''}</small></span>
          <span className="comparison-rank-score">{scoreLabel(item.score)}</span>
        </button>)}
      </div>
      {comparison.mode === 'all_careers' && <p className="comparison-shortlist-note"><Trophy size={15} /> {comparison.state === 'RUNNING' ? `Đang full-match tối đa ${comparison.selectedTotal} nghề gần CV trong nhóm ${comparison.candidateTotal} nghề được duyệt` : `Đã full-match ${comparison.selectedTotal} nghề trong nhóm ${comparison.candidateTotal} nghề được duyệt`}; chỉ top 5 được hiển thị.</p>}
    </div>
    <div id={`comparison-panel-${active.itemId}`} role="tabpanel" className="comparison-detail" tabIndex={-1}>
      {active.result ? <>
        {activeCareer && <div className="comparison-reference-strip panel"><strong>Ngữ cảnh nghề</strong><span>{careerLabel(activeCareer.title)}</span><ReferenceInfo reference={activeCareer} /></div>}
        <MatchingResults result={active.result} target={targetLabel(active)} reference={activeCareer}
          taskId={active.taskId} onAsk={onAsk} />
      </> : active.state === 'FAILED' || active.state === 'CANCELLED' ? <div className="panel comparison-item-error" role="alert"><AlertCircle size={24} /><div><h3>Không hoàn tất mục tiêu này</h3><p>Mục tiêu này gặp lỗi riêng, không ảnh hưởng các kết quả còn lại.</p><code>{active.errorCode || 'MATCH_FAILED'}</code></div></div>
        : <div className="panel comparison-item-pending"><LoaderCircle className="parser-spinner" size={24} /><div><h3>Đang đối chiếu {targetLabel(active)}</h3><p>Hệ thống đang xử lý mục tiêu này. Các JD hoàn tất trước sẽ tiếp tục hiển thị trong danh sách.</p></div></div>}
    </div>
    {comparison.state === 'RUNNING' && <p className="comparison-live-note" role="status"><LoaderCircle className="parser-spinner" size={15} /> Kết quả sẽ tự cập nhật khi từng mục tiêu hoàn tất.</p>}
  </section>;
}
