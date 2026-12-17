import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ShieldCheck, RefreshCw, LoaderCircle, CheckCircle2, BriefcaseBusiness, Circle, Files, ListChecks } from 'lucide-react';
import type { ParsedArtifact } from '../../shared/api/document-types';
import { careers, loadSavedCv, savedCvs } from './api';
import type { Career } from './contracts';
import { useDocumentInput } from './useDocumentInput';
import { useComparison } from './useComparison';
import { DocumentCard } from './DocumentCard';
import { DocumentReview } from './DocumentReview';
import { ComparisonResults } from './ComparisonResults';
import type { AskAdvisor } from './MatchingResults';
import { CareerSelect } from './CareerSelect';
import { CvSourceChooser } from './CvSourceChooser';
import type { SavedCv } from './api';

type TargetMode = 'jds' | 'career';

export function LiveMatchingPanel({ seed, jdSeed, active = true, onAsk }: {
  seed?: ParsedArtifact;
  jdSeed?: ParsedArtifact;
  active?: boolean;
  onAsk?: AskAdvisor;
}) {
  const comparison = useComparison();
  const cv = useDocumentInput('cv', comparison.invalidate, seed);
  const jd1 = useDocumentInput('jd', comparison.invalidate, jdSeed);
  const jd2 = useDocumentInput('jd', comparison.invalidate);
  const jd3 = useDocumentInput('jd', comparison.invalidate);
  const jd4 = useDocumentInput('jd', comparison.invalidate);
  const jd5 = useDocumentInput('jd', comparison.invalidate);
  const jdInputs = [jd1, jd2, jd3, jd4, jd5];
  const [catalog, setCatalog] = useState<Career[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const [savedCvItems, setSavedCvItems] = useState<SavedCv[]>([]);
  const [savedCvLoading, setSavedCvLoading] = useState(true);
  const [savedCvError, setSavedCvError] = useState('');
  const [savedCvOpening, setSavedCvOpening] = useState(false);
  const [reload, setReload] = useState(0);
  const [referenceId, setReferenceId] = useState('');
  const [allCareers, setAllCareers] = useState(false);
  const [jdCount, setJdCount] = useState(1);
  const [targetMode, setTargetMode] = useState<TargetMode>(jdSeed ? 'jds' : 'career');
  const [preparationOpen, setPreparationOpen] = useState(true);
  const loaded = useRef(false);
  const savedLoaded = useRef(false);
  const resultRegion = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!active || loaded.current) return;
    let alive = true;
    setCatalogLoading(true); setCatalogError('');
    careers().then(list => { if (alive) { setCatalog(list); loaded.current = true; } })
      .catch(error => { if (alive) setCatalogError(error instanceof Error ? error.message : 'Không tải được danh mục nghề.'); })
      .finally(() => { if (alive) setCatalogLoading(false); });
    return () => { alive = false; };
  }, [reload, active]);
  useEffect(() => {
    if (!active || savedLoaded.current) return;
    let alive = true;
    setSavedCvLoading(true); setSavedCvError('');
    savedCvs().then(items => { if (alive) { setSavedCvItems(items); savedLoaded.current = true; } })
      .catch(error => { if (alive) setSavedCvError(error instanceof Error ? error.message : 'Không tải được CV đã lưu.'); })
      .finally(() => { if (alive) setSavedCvLoading(false); });
    return () => { alive = false; };
  }, [active]);
  const selectedCareer = catalog.find(career => career.referenceId === referenceId);
  const visibleJdInputs = jdInputs.slice(0, jdCount);
  const selectedJds = visibleJdInputs.filter(input => Boolean(input.name));
  const jdFilesToExtract = visibleJdInputs.filter(input => Boolean(input.file && !input.data && !input.taskId));
  const activeJdIndex = visibleJdInputs.findIndex(input => input.busy || input.polling);
  const jdLocked = comparison.busy || savedCvOpening;
  const jdSelectionLocked = jdLocked || jdInputs.some(input => input.busy || input.polling);
  const working = cv.busy || cv.polling || jdInputs.some(input => input.busy || input.polling) || comparison.busy;
  const jdReady = targetMode === 'jds' && selectedJds.length === jdCount && selectedJds.every(input => input.confirmed && Boolean(input.revisionId));
  const careerReady = targetMode === 'career' && cv.confirmed && (allCareers || Boolean(selectedCareer));
  const ready = cv.confirmed && Boolean(cv.data) && !working && (jdReady || careerReady);
  const hasComparison = Boolean(comparison.reply);
  useEffect(() => {
    setPreparationOpen(!hasComparison);
    if (hasComparison && comparison.reply?.state !== 'RUNNING' && active) {
      resultRegion.current?.focus({ preventScroll: true });
      resultRegion.current?.scrollIntoView({ block: 'start', behavior: 'instant' });
    }
  }, [hasComparison, comparison.reply?.state, active]);
  const step = comparison.reply?.state === 'COMPLETED' || comparison.reply?.state === 'FAILED' ? 3
    : comparison.started || (cv.confirmed && (targetMode === 'career' || selectedJds.length > 0)) ? 2 : cv.data ? 1 : 0;

  function changeMode(mode: TargetMode) {
    if (working) return;
    comparison.invalidate();
    setTargetMode(mode);
    if (mode === 'jds') setAllCareers(false);
  }

  async function extractAllJds() {
    if (jdLocked || !jdFilesToExtract.length) return;
    await Promise.all(jdFilesToExtract.map(input => input.extract()));
  }

  async function chooseSavedCv(item: SavedCv) {
    if (working || savedCvOpening) return;
    setSavedCvOpening(true); setSavedCvError('');
    try { cv.loadArtifact(await loadSavedCv(item)); }
    catch (error) { setSavedCvError(error instanceof Error ? error.message : 'Không thể mở CV đã lưu.'); }
    finally { setSavedCvOpening(false); }
  }

  function startNewComparison() {
    if (working || savedCvOpening) return;
    cv.select(null);
    jdInputs.forEach(input => input.select(null));
    comparison.invalidate();
    setReferenceId(''); setAllCareers(false); setJdCount(1); setTargetMode('career');
    setPreparationOpen(true); setSavedCvError('');
  }

  async function match() {
    if (!ready || !cv.data) return;
    const input = targetMode === 'jds'
      ? { cvRevisionId: cv.revisionId, jdRevisionIds: selectedJds.map(item => item.revisionId).filter(Boolean) }
      : allCareers ? { cvRevisionId: cv.revisionId, allCareers: true }
        : { cvRevisionId: cv.revisionId, referenceId };
    await comparison.start(input, cv.data, comparison.reply?.state === 'FAILED' || Boolean(comparison.reply?.partial));
  }

  return <div className="live-matching-panel">
    <div className="parser-intro match-intro"><div><span className="eyebrow">HIỂU HỒ SƠ · CHỌN CƠ HỘI</span><h1>Đối chiếu rõ.<br /><em>Tự tin bước tiếp.</em></h1>
      <p>Biết CV đã đáp ứng điều gì và cơ hội nào phù hợp nhất với bằng chứng trong hồ sơ.</p></div>
      <div className="match-intro-note"><ShieldCheck size={20} /><div><strong>Bạn luôn là người quyết định</strong><p>Kiểm tra trước khi đối chiếu.<br />Thông tin gốc được giữ nguyên.</p></div></div></div>
    <ol className="parser-steps match-steps" aria-label="Các bước đối chiếu">
      {['Chọn tài liệu', 'Kiểm tra & xác nhận', 'Tiêu chí & đối chiếu', 'Kết quả & dẫn chứng'].map((name, index) =>
        <li key={name} className={index < step ? 'done' : index === step ? 'current' : ''} aria-current={index === step ? 'step' : undefined}>
          <span>{index < step ? <CheckCircle2 size={18} /> : index + 1}</span><strong>{name}</strong></li>)}
    </ol>
    <details className="match-preparation" open={preparationOpen} onToggle={event => setPreparationOpen(event.currentTarget.open)}>
      <summary>{hasComparison ? 'Tài liệu đã xác nhận · mở lại để thay đầu vào' : 'Chuẩn bị tài liệu và mục tiêu'}</summary>
      <div className="match-layout"><div className="match-materials">
        <div className="match-section-heading"><div><span className="eyebrow">01 / TÀI LIỆU</span><h2>Hồ sơ và cơ hội của bạn</h2></div><span className="caption"><Files size={15} /> PDF hoặc DOCX</span></div>
        <div className="match-document-column"><CvSourceChooser items={savedCvItems} loading={savedCvLoading || savedCvOpening} error={savedCvError} selectedName={cv.file ? '' : cv.name}
          disabled={working || savedCvOpening} onSelect={item => void chooseSavedCv(item)} onNew={() => { cv.select(null); setSavedCvError(''); }} />
          <DocumentCard input={cv} locked={working || savedCvOpening} /><DocumentReview key={`cv-${cv.jobId}`} input={cv} locked={working || savedCvOpening} /></div>
        {targetMode === 'jds' && <div className="jd-comparison-inputs">
          <div className="match-section-heading"><div><span className="eyebrow">02 / JD</span><h2>Chọn JD để đối chiếu</h2></div><span className="badge neutral">{selectedJds.length}/{jdCount} đã chọn</span></div>
          <div className="jd-count-picker" role="group" aria-label="Số lượng JD cần đối chiếu"><span>Hiển thị</span>{[1, 2, 3, 4, 5].map(count =>
            <button type="button" key={count} className={jdCount === count ? 'is-active' : ''} aria-pressed={jdCount === count} disabled={jdSelectionLocked} onClick={() => { if (jdCount !== count) { comparison.invalidate(); setJdCount(count); } }}>{count}</button>)}<span>JD</span></div>
          <p className="caption">Chọn từ 1 đến 5 JD. Mỗi JD cần được trích xuất và xác nhận trước khi so sánh.</p>
           <div className="jd-batch-actions"><button className="button primary" type="button" disabled={jdLocked || !jdFilesToExtract.length} onClick={() => void extractAllJds()}>
             {working && activeJdIndex >= 0 ? <LoaderCircle className="parser-spinner" size={16} /> : <Files size={16} />}
             {working && activeJdIndex >= 0 ? `Đang trích xuất JD ${activeJdIndex + 1}/${jdCount}` : 'Trích xuất tất cả JD'}
           </button></div>
           <div className="jd-slot-grid">{visibleJdInputs.map((input, index) => <div className="jd-slot" key={index}><DocumentCard input={input} locked={jdLocked || input.busy || input.polling} slot={index + 1} hideExtract /><DocumentReview key={`jd-${index}-${input.jobId}`} input={input} locked={jdLocked || input.busy || input.polling} /></div>)}</div>
        </div>}
      </div><aside className="match-action-rail" aria-label="Chuẩn bị đối chiếu">
        <section className="panel match-target" aria-label="Mục tiêu đối chiếu"><div className="match-card-heading"><BriefcaseBusiness size={23} /><div>
          <span className="eyebrow">03 / MỤC TIÊU</span><h2>Bạn muốn so với gì?</h2></div></div>
          <div className="match-mode-switch" role="group" aria-label="Chế độ đối chiếu">
            <button className={targetMode === 'jds' ? 'is-active' : ''} aria-pressed={targetMode === 'jds'} disabled={working} onClick={() => changeMode('jds')}><ListChecks size={16} /> Nhiều JD</button>
            <button className={targetMode === 'career' ? 'is-active' : ''} aria-pressed={targetMode === 'career'} disabled={working} onClick={() => changeMode('career')}><BriefcaseBusiness size={16} /> Nghề nghiệp</button>
          </div>
          {targetMode === 'jds' ? <div className="match-selected-target"><strong>{selectedJds.length}/{jdCount} JD đã chọn</strong><p>{jdReady ? 'Tất cả JD đã xác nhận và sẵn sàng so sánh.' : `Thêm và xác nhận đủ ${jdCount} JD để bắt đầu.`}</p></div> : <>
            <p className="match-target-hint">Chọn một nghề cụ thể hoặc để hệ thống tìm top 5 nghề phù hợp nhất.</p>
            <label className="career-all-toggle"><input type="checkbox" checked={allCareers} disabled={working || catalogLoading || Boolean(catalogError)} onChange={event => { comparison.invalidate(); setAllCareers(event.target.checked); setReferenceId(''); }} /> <span>So sánh với tất cả nghề đã duyệt</span></label>
            {!allCareers && (catalogLoading ? <p role="status"><LoaderCircle className="parser-spinner" size={16} /> Đang tải các nghề đã duyệt…</p>
              : catalogError ? <p className="match-error" role="alert">{catalogError}</p>
              : !catalog.length ? <div className="match-empty"><h3>Chưa có nghề đã duyệt</h3><p>Bạn có thể thêm JD để đối chiếu theo vị trí cụ thể.</p></div>
              : <CareerSelect catalog={catalog} value={referenceId} disabled={working} onChange={value => { comparison.invalidate(); setReferenceId(value); }} />)}
            {!catalogLoading && <button className="button plain" disabled={working} onClick={() => { loaded.current = false; comparison.invalidate(); setReferenceId(''); setReload(value => value + 1); }}><RefreshCw size={15} /> Tải lại danh mục</button>}
          </>}
          <div className="match-readiness"><h3>Trước khi bắt đầu</h3><ul>
            <li className={cv.confirmed ? 'is-ready' : ''}>{cv.confirmed ? <CheckCircle2 size={17} /> : <Circle size={17} />}<span>CV đã kiểm tra và xác nhận</span></li>
            <li className={ready ? 'is-ready' : ''}>{ready ? <CheckCircle2 size={17} /> : <Circle size={17} />}<span>{targetMode === 'jds' ? `${selectedJds.length || 'Chưa có'} JD đã sẵn sàng` : allCareers ? 'Sẵn sàng tìm top nghề' : 'Nghề mục tiêu đã được chọn'}</span></li>
          </ul></div>
          <div className="match-run"><button className="button primary" disabled={!ready} aria-busy={comparison.busy} onClick={() => void match()}>
            {comparison.busy ? <LoaderCircle className="parser-spinner" size={18} /> : <ArrowRight size={18} />}
            {comparison.busy ? 'Đang đối chiếu…' : hasComparison ? 'Chạy lại lượt so sánh' : 'Chạy đối chiếu CV'}</button>
            {comparison.comparisonId && !comparison.busy && comparison.reply?.state === 'RUNNING' && <button className="button secondary" onClick={comparison.resume}><RefreshCw size={16} /> Kiểm tra kết quả</button>}</div>
          <p className="caption match-next-step">{!cv.name ? 'Bắt đầu bằng cách chọn CV của bạn.' : !cv.data ? 'Trích xuất CV để kiểm tra nội dung.' : !cv.confirmed ? 'Kiểm tra và xác nhận CV.' : !ready ? 'Hoàn tất các mục tiêu đã chọn để sẵn sàng.' : 'Bạn có thể bắt đầu đối chiếu.'}</p>
          {comparison.busy && <p role="status" aria-live="polite">Đang xử lý các mục tiêu theo hàng đợi có giới hạn. Kết quả sẽ xuất hiện từng phần…</p>}
          {comparison.error && <p className="match-error" role="alert">{comparison.error}</p>}
        </section>
        <div className="match-rail-note"><ShieldCheck size={18} /><p>Điểm phản ánh rubric của hệ thống, không phải xác suất được tuyển.</p></div>
      </aside></div>
    </details>
    {comparison.reply && <div ref={resultRegion} className="match-result-region" tabIndex={-1} aria-label="Kết quả so sánh đã sẵn sàng">
      <div className="match-result-actions"><span><CheckCircle2 size={17} /> {comparison.reply.state === 'RUNNING' ? 'Đang cập nhật kết quả' : comparison.reply.partial ? 'Đối chiếu hoàn tất một phần' : 'Đối chiếu hoàn tất'}</span><div>
        <button className="button plain" onClick={() => setPreparationOpen(open => !open)}>{preparationOpen ? 'Thu gọn tài liệu' : 'Xem và chỉnh sửa tài liệu'}</button>
        <button className="button secondary" disabled={working || savedCvOpening} onClick={startNewComparison}><RefreshCw size={15} /> Tạo lượt mới</button>
      </div></div>
      <ComparisonResults comparison={comparison.reply} careers={catalog} onAsk={onAsk} />
    </div>}
  </div>;
}
