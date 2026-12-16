import { useEffect, useRef, useState } from 'react';
import { validateDocument } from '../../shared/lib/document-rules';
import { uploadCv, startWorkflow, workflowState, readDocument } from './parser-api';
import { UploadCloud, FileText, ShieldCheck, CheckCircle2, AlertCircle, LoaderCircle, ArrowRight, X, Clock3, RefreshCw } from 'lucide-react';
import { ParsedCvSummary } from './ParsedCvSummary';
import type { ParsedArtifact } from '../../shared/api/document-types';

type Run = { cvId: string; taskId: string };
export function LiveParserPanel({ onParsed, onDocumentChange, onMatch }: {
  onParsed?: (artifact: ParsedArtifact) => void; onDocumentChange?: () => void; onMatch?: () => void;
} = {}) {
  const [file, setFile] = useState<File | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [cvId, setCvId] = useState<string | null>(null);
  const ids = useRef({ upload: crypto.randomUUID(), workflow: crypto.randomUUID() });
  const generation = useRef(0);
  const timing = useRef<{ started: number; uploadMs: number; workflowMs: number } | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState<number | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [polling, setPolling] = useState(false);
  const [status, setStatus] = useState('Chọn CV để bắt đầu.');
  const [error, setError] = useState('');
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [runStopped, setRunStopped] = useState(false);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const submitting = useRef(false);
  const selectedSignature = useRef('');
  useEffect(() => () => { generation.current++; }, []);
  useEffect(() => {
    if (!run || !polling) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const started = Date.now();
    let lastWorkflowCheck = -Infinity;
    async function poll() {
      try {
        const document = await readDocument(run!.cvId, run!.taskId);
        if (!active) return;
        if (document?.state === 'COMPLETED' && document.data) {
          setStatus('Trích xuất hoàn tất. Nội dung CV đã sẵn sàng để kiểm tra.');
          if (timing.current) {
            const ended = performance.now();
            setElapsedSeconds((ended - timing.current.started) / 1000);
            performance.clearMeasures('parser-upload-to-json');
            performance.measure('parser-upload-to-json', { start: timing.current.started, end: ended });
          }
          setResult(document.data);
          if (document.jobId) onParsed?.({ cvId: run!.cvId, taskId: run!.taskId, jobId: document.jobId, data: document.data, filename: file?.name || 'CV' });
          setPolling(false); return;
        }
        if (document?.state === 'FAILED' || document?.state === 'CANCELLED') {
          setStatus('Lượt trích xuất đã dừng.');
          setError(document.errorCode === 'LLM_QUOTA_EXHAUSTED'
            ? 'Gemini đã hết hạn mức theo ngày. Cần đợi quota được cấp lại hoặc cập nhật cấu hình Gemini trước khi thử lại.'
            : document.errorCode === 'LLM_MODEL_UNAVAILABLE'
              ? 'Model Gemini hiện tại không khả dụng cho tài khoản này. Cần cập nhật cấu hình model trước khi thử lại.'
              : document.errorCode === 'LLM_UNAVAILABLE' || document.errorCode === 'LLM_TIMEOUT'
                ? 'Gemini đang bận hoặc phản hồi quá lâu. Hãy thử lại sau giây lát.'
                : document.errorCode === 'LLM_RESPONSE_INVALID'
                  ? 'Gemini trả về dữ liệu không hợp lệ. Hãy thử trích xuất lại.'
              : document.errorCode || 'Lượt trích xuất đã dừng.');
          setRunStopped(true); setPolling(false); return;
        }
        // Document reads already reconcile terminal workflows on the backend.
        // Retain a periodic check for a workflow that has not created a job yet.
        let state: string | undefined;
        if (Date.now() - lastWorkflowCheck >= 5000
          && (document?.state !== 'RUNNING' || Date.now() - started >= 5000)) {
          lastWorkflowCheck = Date.now();
          const workflow = await workflowState(run!.taskId);
          state = workflow.state;
          setProgress(workflow.progress);
        }
        if (!active) return;
        const slow = timing.current && performance.now() - timing.current.started >= 5000;
        setStatus(document?.state === 'RUNNING'
          ? slow ? 'CV đang tiếp tục được trích xuất. Bạn không cần tải lại tệp.' : 'Đang đọc và trích xuất nội dung CV…'
          : slow ? 'Lượt này đang chờ xử lý. Hệ thống vẫn giữ yêu cầu của bạn.' : 'Đã nhận tài liệu. Đang chờ xử lý…');
        if (state === 'FAILED' || state === 'CANCELLED') {
          setRunStopped(true);
          setError(document?.errorCode || 'Workflow đã dừng. Hãy kiểm tra trạng thái dịch vụ và tệp đầu vào.');
          setPolling(false); return;
        }
        if (Date.now() - started > 10 * 60 * 1000) throw new Error('Đã chờ 10 phút. Bạn có thể tiếp tục kiểm tra mà không tải lại file.');
        timer = setTimeout(() => void poll(), Date.now() - started < 15000 ? 500 : 2000);
      } catch (reason) {
        if (active) { setError(reason instanceof Error ? reason.message : 'Không lấy được kết quả.'); setPolling(false); }
      }
    }
    void poll();
    return () => { active = false; clearTimeout(timer); };
  }, [run, polling]);
  async function submit() {
    if (!file || busy || submitting.current) return;
    submitting.current = true;
    const current = ++generation.current;
    const started = performance.now();
    if (runStopped) {
      // A confirmed terminal Workflow needs a new request identity. Network
      // errors still reuse the existing identity to avoid duplicate creation.
      ids.current.workflow = crypto.randomUUID();
      timing.current = null;
      setRunStopped(false);
    }
    if (!timing.current) timing.current = { started, uploadMs: 0, workflowMs: 0 };
    setElapsedSeconds(null);
    setProgress(0);
    setBusy(true); setError(''); setResult(null); setStatus(cvId ? 'Đang chuẩn bị trích xuất…' : 'Đang tải CV lên…');
    try {
      const uploaded = cvId || await uploadCv(file, ids.current.upload);
      if (current !== generation.current) return;
      timing.current!.uploadMs = performance.now() - started;
      performance.clearMeasures('parser-upload');
      performance.measure('parser-upload', { start: started, end: performance.now() });
      setCvId(uploaded); setStatus('Đang chuẩn bị trích xuất…');
      const taskId = await startWorkflow(uploaded, ids.current.workflow);
      if (current !== generation.current) return;
      timing.current!.workflowMs = performance.now() - started - timing.current!.uploadMs;
      performance.clearMeasures('parser-workflow-create');
      performance.measure('parser-workflow-create', { start: started + timing.current!.uploadMs, end: performance.now() });
      setRun({ cvId: uploaded, taskId }); setPolling(true);
    } catch (reason) {
      if (current === generation.current) setError(reason instanceof Error ? reason.message : 'Không hoàn tất được yêu cầu.');
    } finally {
      submitting.current = false;
      if (current === generation.current) setBusy(false);
    }
  }
  function selectFile(selected: File | null) {
    const signature = selected ? `${selected.name}:${selected.size}:${selected.lastModified}` : '';
    if (selected && selectedSignature.current === signature) return;
    selectedSignature.current = signature;
    onDocumentChange?.();
    if (busy || polling) return;
    generation.current++; setRun(null); setCvId(null); setResult(null); setPolling(false);
    timing.current = null; setElapsedSeconds(null); setProgress(null); setRunStopped(false);
    ids.current = { upload: crypto.randomUUID(), workflow: crypto.randomUUID() };
    const message = selected ? validateDocument(selected) : null;
    setFile(message ? null : selected); setError(message || '');
    setStatus(selected && !message ? 'CV đã được chọn. Bạn có thể bắt đầu trích xuất.' : 'Chọn CV để bắt đầu.');
    if (!selected && fileInput.current) fileInput.current.value = '';
  }
  const working = busy || polling;
  const step = result ? 2 : cvId ? 1 : 0;
  return <div className="live-parser-panel">
    <div className="parser-intro"><div><span className="eyebrow">CV & ĐỐI CHIẾU</span>
      <h1>{result ? 'CV đã sẵn sàng để đối chiếu.' : 'Chuẩn bị CV cho cơ hội tiếp theo.'}</h1><p>{result ? 'Kiểm tra nội dung CV, chọn JD hoặc nghề mục tiêu rồi bắt đầu đối chiếu.' : 'Chọn CV một lần để hệ thống trích xuất nội dung và lưu vào lịch sử.'}</p></div>
      <span className="parser-security"><ShieldCheck size={17} /> Tài liệu thuộc tài khoản của bạn</span>
    </div>
    <ol className="parser-steps" aria-label="Các bước trích xuất">{['Chọn tài liệu', 'Trích xuất nội dung', 'Kiểm tra kết quả'].map((name, index) =>
      <li key={name} className={index < step || result ? 'done' : index === step ? 'current' : ''} aria-current={index === step ? 'step' : undefined}>
        <span>{index < step || result ? <CheckCircle2 size={18} /> : index + 1}</span><strong>{name}</strong>
      </li>)}</ol>
    {!result && <div className="parser-workspace-grid">
      <section className="panel parser-upload-card" aria-labelledby="upload-title">
        <div className="parser-card-heading"><span className="icon-tile"><FileText size={23} /></span>
          <div><h2 id="upload-title">Tải CV của bạn</h2><p>Một tài liệu, những thông tin quan trọng.</p></div><span className="badge neutral">PDF / DOCX</span></div>
        <label htmlFor="live-cv" className={`parser-dropzone ${dragging ? 'dragging' : ''} ${working ? 'disabled' : ''}`}
          onDragOver={(event) => { event.preventDefault(); if (!working) setDragging(true); }}
          onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false);
            if (!working && event.dataTransfer.files.length === 1) selectFile(event.dataTransfer.files[0]);
            else if (!working) setError('Vui lòng chọn một CV mỗi lượt.'); }}>
          <input ref={fileInput} id="live-cv" className="sr-only" aria-label="Chọn CV" type="file" accept=".pdf,.docx"
            disabled={working} onChange={(event) => selectFile(event.target.files?.[0] || null)} />
          <span className="parser-upload-icon"><UploadCloud size={30} /></span>
          <strong>Kéo thả CV vào đây</strong><span>hoặc chọn tệp từ thiết bị của bạn</span>
          <span className="parser-file-button">{file ? 'Chọn CV khác' : 'Chọn CV'} <ArrowRight size={16} /></span><small>PDF hoặc DOCX · Tối đa 10 MB</small>
        </label>
        {file && <div className="parser-selected-file"><FileText size={22} /><div><strong>{file.name}</strong>
          <span>{(file.size / 1024).toFixed(1)} KB · {result ? 'Đã trích xuất' : working ? 'Đang xử lý' : 'Sẵn sàng trích xuất'}</span></div>
          <button className="icon-button" aria-label="Bỏ tệp đã chọn" disabled={working} onClick={() => selectFile(null)}><X size={18} /></button></div>}
        <div className="parser-upload-actions"><button className="button primary" aria-busy={working}
          disabled={!file || working || Boolean(result)} onClick={() => void submit()}>
          {working ? <LoaderCircle className="parser-spinner" size={18} /> : <ArrowRight size={18} />}
          {busy ? 'Đang gửi CV…' : polling ? 'Đang trích xuất…' : result ? 'Đã trích xuất CV' : runStopped ? 'Tạo lượt trích xuất mới' : cvId ? 'Thử lại gửi yêu cầu' : 'Tải lên và trích xuất'}
        </button>{run && !working && !result && <button className="button secondary" onClick={() => { setError(''); setPolling(true); }}><RefreshCw size={16} /> Kiểm tra kết quả</button>}</div>
        <p className="parser-disclosure"><ShieldCheck size={15} /> Nội dung được gửi tới Google Gemini để trích xuất.</p>
      </section>
      <aside className="parser-guide panel"><span className="eyebrow">MỘT VÀI GỢI Ý NHỎ</span><h2>Để đọc CV chính xác hơn</h2>
        <ul><li><span>01</span><div><strong>Chọn bản CV rõ nội dung</strong><p>Ưu tiên PDF có thể chọn văn bản hoặc tệp Word.</p></div></li>
          <li><span>02</span><div><strong>Giữ nguyên thông tin thật</strong><p>Học vấn, kỹ năng và kinh nghiệm được đọc từ tài liệu của bạn.</p></div></li>
          <li><span>03</span><div><strong>Kiểm tra trước khi sử dụng</strong><p>AI có thể đọc thiếu hoặc sai. Bạn luôn là người kiểm tra cuối cùng.</p></div></li></ul>
        <div className="parser-guide-footer"><ShieldCheck size={20} /><p>Hỗ trợ CV tiếng Việt và tiếng Anh. Chưa hỗ trợ PDF dạng ảnh.</p></div>
      </aside>
    </div>}
    <div className={`parser-status ${error ? 'has-error' : result ? 'has-result' : ''}`}>
      {error ? <AlertCircle size={21} /> : result ? <CheckCircle2 size={21} /> : working ? <LoaderCircle className="parser-spinner" size={21} /> : <Clock3 size={21} />}
      <div><p role="status" aria-live="polite">{status}</p>{working && progress !== null && <div className="parser-progress" role="progressbar" aria-label="Tiến độ trích xuất CV" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><span style={{width:`${progress}%`}} /><strong>{progress}%</strong></div>}{error && <p role="alert">{error}</p>}
        {elapsedSeconds !== null && <span className="caption">Thời gian trích xuất: {elapsedSeconds.toFixed(1)} giây.</span>}</div>
    </div>
    {result && <section className="panel parser-result-panel"><ParsedCvSummary data={result} filename={file?.name || 'cv'} />
      {onMatch && <button className="button primary" onClick={onMatch}><ArrowRight size={17} /> Đối chiếu CV với JD hoặc nghề nghiệp</button>}
    </section>}
    {run && <details className="parser-task-details"><summary>Chi tiết lượt trích xuất</summary><p>CV: {run.cvId}<br />Tác vụ: {run.taskId}</p>
      {elapsedSeconds !== null && timing.current && <p>Tải tệp: {(timing.current.uploadMs / 1000).toFixed(1)} giây · Tạo lượt: {(timing.current.workflowMs / 1000).toFixed(1)} giây · Chờ và nhận JSON: {Math.max(0, elapsedSeconds - (timing.current.uploadMs + timing.current.workflowMs) / 1000).toFixed(1)} giây.</p>}
    </details>}
  </div>;
}
