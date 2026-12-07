import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ShieldCheck, RefreshCw, LoaderCircle, CheckCircle2, BriefcaseBusiness, Circle, Files } from 'lucide-react';
import type { ParsedArtifact } from '../../shared/api/document-types';
import { careers } from './api';
import type { Career, RequirementResult } from './contracts';
import { useDocumentInput } from './useDocumentInput';
import { useMatching } from './useMatching';
import { DocumentCard } from './DocumentCard';
import { DocumentReview } from './DocumentReview';
import { MatchingResults, ReferenceInfo } from './MatchingResults';
import { CareerSelect } from './CareerSelect';
import { careerLabel } from './career-labels';

export function LiveMatchingPanel({ seed, jdSeed, active = true, onAskAdvisor }: { seed?: ParsedArtifact; jdSeed?: ParsedArtifact; active?: boolean;
  onAskAdvisor?: (taskId: string, requirement: RequirementResult) => void }) {
  const matching = useMatching();
  const cv = useDocumentInput('cv', matching.invalidate, seed);
  const jd = useDocumentInput('jd', matching.invalidate, jdSeed);
  const [catalog, setCatalog] = useState<Career[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const [reload, setReload] = useState(0);
  const [referenceId, setReferenceId] = useState('');
  const [targetSnapshot, setTargetSnapshot] = useState<{ name: string; reference?: Career } | null>(null);
  const loaded = useRef(false);
  const [preparationOpen, setPreparationOpen] = useState(true);
  const resultRegion = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!active || loaded.current) return;
    let alive = true; setCatalogLoading(true); setCatalogError('');
    careers().then(list => { if (alive) { setCatalog(list); loaded.current = true; } }).catch(error => { if (alive) setCatalogError(error instanceof Error ? error.message : 'Không tải được danh mục nghề.'); })
      .finally(() => { if (alive) setCatalogLoading(false); });
    return () => { alive = false; };
  }, [reload, active]);
  const hasJd = Boolean(jd.name);
  const selected = catalog.find(c => c.referenceId === referenceId);
  const working = cv.busy || cv.polling || jd.busy || jd.polling || matching.busy;
  const ready = cv.confirmed && cv.data && (!hasJd || jd.confirmed) && (hasJd || (selected && !catalogLoading && !catalogError)) && !working;
  const result = !matching.error && matching.reply?.state === 'COMPLETED' ? matching.reply.result : null;
  const terminal = matching.reply?.state === 'FAILED' || matching.reply?.state === 'CANCELLED';
  useEffect(() => {
    setPreparationOpen(!result);
    if (result && active) {
      resultRegion.current?.focus({ preventScroll: true });
      resultRegion.current?.scrollIntoView({ block: 'start', behavior: 'instant' });
    }
  }, [result, active]);
  const step = result ? 3 : matching.started || (cv.confirmed && (!hasJd || jd.confirmed)) ? 2 : cv.data ? 1 : 0;
  async function match() {
    if (!ready || !cv.data) return;
    setTargetSnapshot({ name: hasJd ? jd.name : careerLabel(selected!.title), reference: hasJd ? undefined : selected });
    await matching.start({ cvRevisionId: cv.revisionId, ...(hasJd ? { jdRevisionId: jd.revisionId } : { referenceId }) }, cv.data, terminal || Boolean(result));
  }
  function startNewComparison() {
    if (working) return;
    // A completed comparison is immutable. Clear both inputs and the selected
    // target so the next run must begin from the document selection screen.
    cv.select(null);
    jd.select(null);
    setReferenceId('');
    setTargetSnapshot(null);
    setPreparationOpen(true);
  }
  return <div className="live-matching-panel">
    <div className="parser-intro match-intro"><div><span className="eyebrow">HIỂU HỒ SƠ · CHỌN CƠ HỘI</span><h1>Đối chiếu rõ.<br /><em>Tự tin bước tiếp.</em></h1>
      <p>Biết CV đã đáp ứng điều gì và cần bổ sung bằng chứng ở đâu.</p></div>
      <div className="match-intro-note"><ShieldCheck size={20} /><div><strong>Bạn luôn là người quyết định</strong><p>Kiểm tra trước khi đối chiếu.<br />Thông tin gốc được giữ nguyên.</p></div></div></div>
    <ol className="parser-steps match-steps" aria-label="Các bước đối chiếu">
      {['Chọn tài liệu', 'Kiểm tra & xác nhận', 'Tiêu chí & đối chiếu', 'Kết quả & dẫn chứng'].map((name, index) =>
        <li key={name} className={index < step ? 'done' : index === step ? 'current' : ''} aria-current={index === step ? 'step' : undefined}>
          <span>{index < step ? <CheckCircle2 size={18} /> : index + 1}</span><strong>{name}</strong></li>)}
    </ol>
    <details className="match-preparation" open={preparationOpen} onToggle={event => setPreparationOpen(event.currentTarget.open)}>
    <summary>{result ? `Tài liệu đã xác nhận · ${hasJd ? 'CV và JD' : 'CV và nghề mục tiêu'}` : 'Chuẩn bị tài liệu và mục tiêu'}</summary>
    <div className="match-layout"><div className="match-materials">
    <div className="match-section-heading"><div><span className="eyebrow">01 / TÀI LIỆU</span><h2>Hồ sơ và cơ hội của bạn</h2></div><span className="caption"><Files size={15} /> PDF hoặc DOCX</span></div>
    <div className="match-input-grid">
      <div className="match-document-column"><DocumentCard input={cv} locked={matching.busy} /><DocumentReview key={`cv-${cv.jobId}`} input={cv} locked={matching.busy} /></div>
      <div className="match-document-column"><DocumentCard input={jd} locked={matching.busy} />{hasJd && <DocumentReview key={`jd-${jd.jobId}`} input={jd} locked={matching.busy} />}</div>
    </div>
    <p className="caption match-provider-note"><ShieldCheck size={15} /> Google Gemini đọc nội dung tài liệu. Bạn kiểm tra và xác nhận kết quả trước khi đối chiếu.</p>
    </div><aside className="match-action-rail" aria-label="Chuẩn bị đối chiếu">
    <section className="panel match-target" aria-label="Tiêu chí đối chiếu"><div className="match-card-heading"><BriefcaseBusiness size={23} /><div>
      <span className="eyebrow">02 / MỤC TIÊU</span><h2>{hasJd ? 'JD bạn cung cấp' : 'Bạn đang hướng tới đâu?'}</h2></div></div>
      {hasJd ? <div className="match-selected-target"><strong>{jd.name}</strong><p>{jd.confirmed ? 'Đối chiếu theo các yêu cầu trong JD đã xác nhận.' : jd.error ? 'JD chưa hợp lệ hoặc chưa xử lý xong. Kiểm tra thông báo ở tệp và thử lại.' : 'Trích xuất, kiểm tra và xác nhận JD này trước khi đối chiếu.'}</p></div> : <>
        <p className="match-target-hint">Chọn nghề trong danh mục đã duyệt, hoặc thêm JD ở phần tài liệu.</p>
        {catalogLoading ? <p role="status"><LoaderCircle className="parser-spinner" size={16} /> Đang tải các nghề đã duyệt…</p>
          : catalogError ? <p className="match-error" role="alert">{catalogError}</p>
          : !catalog.length ? <div className="match-empty"><h3>Chưa có nghề đã duyệt trong danh mục</h3><p>Nhánh đối chiếu theo nghề cần tiêu chí đã được duyệt. Bạn có thể thêm JD để đối chiếu theo vị trí cụ thể.</p></div>
          : <CareerSelect catalog={catalog} value={referenceId} disabled={working}
            onChange={value => { matching.invalidate(); setReferenceId(value); }} />}
        {!catalogLoading && <button className="button plain" disabled={working} onClick={() => { loaded.current = false; matching.invalidate(); setReferenceId(''); setReload(n => n + 1); }}><RefreshCw size={15} /> Tải lại danh mục</button>}
        {selected && <details className="career-source-details"><summary>Thông tin nguồn tham chiếu</summary>
          <p className="caption">Tên gốc: {selected.title}</p><ReferenceInfo reference={selected} /></details>}
      </>}
      <div className="match-readiness"><h3>Trước khi bắt đầu</h3><ul>
        {[{ done: cv.confirmed, text: 'CV đã kiểm tra và xác nhận' },
          { done: hasJd ? jd.confirmed : Boolean(selected), text: hasJd ? 'JD đã kiểm tra và xác nhận' : 'Nghề mục tiêu đã được chọn' }].map(item =>
          <li key={item.text} className={item.done ? 'is-ready' : ''}>{item.done ? <CheckCircle2 size={17} /> : <Circle size={17} />}<span>{item.text}</span></li>)}
      </ul></div>
      <div className="match-run"><button className="button primary" disabled={!ready} aria-busy={matching.busy} onClick={() => void match()}>
        {matching.busy ? <LoaderCircle className="parser-spinner" size={18} /> : <ArrowRight size={18} />}
        {matching.busy ? 'Đang đối chiếu…' : result ? 'Chạy lại với tài liệu đã xác nhận' : terminal ? 'Tạo lượt đối chiếu mới' : matching.started ? 'Tiếp tục lượt đối chiếu' : 'Chạy đối chiếu CV'}
      </button>{matching.taskId && !matching.busy && !result && !terminal && <button className="button secondary" onClick={matching.resume}><RefreshCw size={16} /> Kiểm tra kết quả đối chiếu</button>}</div>
      <p className="caption match-next-step">{!cv.name ? 'Bắt đầu bằng cách chọn CV của bạn.' : !cv.data ? 'Trích xuất CV để kiểm tra nội dung.' : !cv.confirmed ? 'Kiểm tra và xác nhận CV bên cạnh.' : hasJd && !jd.confirmed ? 'Kiểm tra và xác nhận JD để tiếp tục.' : !hasJd && !selected ? 'Chọn nghề mục tiêu để sẵn sàng đối chiếu.' : 'Bạn có thể đối chiếu khi đã sẵn sàng.'}</p>
      {matching.busy && <p role="status" aria-live="polite">{matching.reply?.state === 'RUNNING' ? 'Đang đối chiếu từng yêu cầu và tìm dẫn chứng trong CV…' : 'Đã gửi yêu cầu. Đang chờ kết quả từ hệ thống…'}</p>}
      {matching.error && <p className="match-error" role="alert">{matching.error}</p>}
    </section>
    <div className="match-rail-note"><ShieldCheck size={18} /><p>Điểm giúp bạn hiểu mức đáp ứng theo tiêu chí, không phải xác suất được tuyển.</p></div>
    </aside></div>
    </details>
    {result && targetSnapshot && <div ref={resultRegion} className="match-result-region" tabIndex={-1} aria-label="Kết quả đã sẵn sàng">
      <div className="match-result-actions"><span><CheckCircle2 size={17} /> Đối chiếu hoàn tất</span><div>
        <button className="button plain" onClick={() => setPreparationOpen(open => !open)}>{preparationOpen ? 'Thu gọn tài liệu' : 'Xem và chỉnh sửa tài liệu'}</button>
        <button className="button secondary" disabled={working} onClick={startNewComparison}><RefreshCw size={15} /> Tạo lượt đối chiếu mới</button>
      </div></div>
      <MatchingResults key={matching.taskId} result={result} target={targetSnapshot.name} reference={targetSnapshot.reference}
        onAsk={onAskAdvisor && matching.taskId ? requirement => onAskAdvisor(matching.taskId as string, requirement) : undefined} />
    </div>}
  </div>;
}
