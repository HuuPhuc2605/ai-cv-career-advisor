import { useEffect, useRef, useState } from 'react';
import { validateDocument } from '../../shared/lib/document-rules';
import type { DocumentRole, ParsedArtifact } from '../../shared/api/document-types';
import { confirmRevision, extractDocument, readExtraction, readExtractionWorkflow, saveRevision, uploadDocument } from './api';
import { parseDocument, reviewError } from './contracts';
import type { ReviewDocument } from './contracts';

const identity = () => ({ upload: crypto.randomUUID(), workflow: crypto.randomUUID(), revision: crypto.randomUUID() });
const message = (error: unknown) => error instanceof Error ? error.message : 'Không thể hoàn tất yêu cầu.';
export function extractionError(code: string | null): string {
  if (code === 'LLM_QUOTA_EXHAUSTED') return 'Gemini đã hết hạn mức. Thử lại khi quota khả dụng.';
  if (code === 'LLM_MODEL_UNAVAILABLE') return 'Model trích xuất chưa khả dụng. Cần kiểm tra cấu hình dịch vụ.';
  if (code === 'LLM_UNAVAILABLE' || code === 'LLM_TIMEOUT') return 'Gemini đang bận hoặc phản hồi quá lâu. Hãy thử lại sau giây lát.';
  if (code === 'LLM_RESPONSE_INVALID') return 'Gemini trả về dữ liệu không hợp lệ. Hãy thử trích xuất lại.';
  return 'Không trích xuất được tài liệu. Hãy kiểm tra tệp và thử lại.';
}
export function useDocumentInput(role: DocumentRole, invalidate: () => void, seed?: ParsedArtifact) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState(seed?.filename || '');
  const [cvId, setCvId] = useState(seed?.cvId || '');
  const [taskId, setTaskId] = useState(seed?.taskId || '');
  const [jobId, setJobId] = useState(seed?.jobId || '');
  const [data, setData] = useState<ReviewDocument | null>(() => {
    try { return seed ? parseDocument(seed.data, role) : null; } catch { return null; }
  });
  const [revisionId, setRevisionId] = useState(seed?.revisionId || '');
  const [confirmed, setConfirmed] = useState(Boolean(seed?.confirmed));
  const [busy, setBusy] = useState(false);
  const [polling, setPolling] = useState(false);
  const [progress, setProgress] = useState<number | null>(seed ? 100 : null);
  const [terminal, setTerminal] = useState(false);
  const [error, setError] = useState(seed && !data ? 'CV vừa trích xuất thiếu dữ liệu nguồn hợp lệ. Chọn lại CV để đối chiếu.' : '');
  const [status, setStatus] = useState(seed ? 'Kiểm tra nội dung CV vừa trích xuất.' : 'Chưa chọn tài liệu.');
  const [pendingSave, setPendingSave] = useState(false);
  const ids = useRef(identity());
  const generation = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const saved = useRef(Boolean(seed?.revisionId));
  const saving = useRef(false);
  const extracting = useRef(false);
  const selectedSignature = useRef('');
  useEffect(() => () => { generation.current++; clearTimeout(timer.current); }, []);
  function select(selected: File | null) {
    const signature = selected ? `${selected.name}:${selected.size}:${selected.lastModified}` : '';
    if (selected && selectedSignature.current === signature) return;
    selectedSignature.current = signature;
    generation.current++; clearTimeout(timer.current); invalidate(); ids.current = identity();
    const problem = selected ? validateDocument(selected) : null;
    setFile(problem ? null : selected); setName(selected?.name || '');
    setCvId(''); setTaskId(''); setJobId(''); setData(null); setRevisionId(''); setConfirmed(false);
    setBusy(false); setPolling(false); setProgress(null); setTerminal(false); setPendingSave(false); saved.current = false; saving.current = false;
    setError(problem || ''); setStatus(selected && !problem ? 'Sẵn sàng trích xuất.' : 'Chưa chọn tài liệu.');
  }
  function loadArtifact(artifact: ParsedArtifact) {
    generation.current++; clearTimeout(timer.current); invalidate(); ids.current = identity();
    try {
      const next = parseDocument(artifact.data, role);
      selectedSignature.current = '';
      setFile(null); setName(artifact.filename); setCvId(artifact.cvId); setTaskId(artifact.taskId); setJobId(artifact.jobId);
      setData(next); setRevisionId(artifact.revisionId || ''); setConfirmed(Boolean(artifact.confirmed)); setBusy(false); setPolling(false);
      setProgress(100); setTerminal(false); setPendingSave(false); saved.current = Boolean(artifact.revisionId); saving.current = false;
      setError(''); setStatus('Đã chọn CV đã lưu. Kiểm tra lại nội dung trước khi đối chiếu.');
    } catch (error) {
      setFile(null); setData(null); setRevisionId(''); setConfirmed(false); setError(message(error)); setStatus('Không thể mở CV đã lưu.');
    }
  }
  function poll(documentId: string, workflowId: string, epoch: number) {
    const started = Date.now();
    let lastWorkflowCheck = -Infinity;
    setPolling(true); setError('');
    async function check() {
      try {
        const reply = await readExtraction(documentId, workflowId, role);
        if (epoch !== generation.current) return;
        if (reply?.state === 'COMPLETED') {
          if (!reply.data || !reply.jobId) throw new Error('Kết quả trích xuất chưa đầy đủ.');
          setData(reply.data); setJobId(reply.jobId); setProgress(100); setPolling(false); setStatus('Trích xuất hoàn tất. Kiểm tra và xác nhận nội dung.'); return;
        }
        if (reply?.state === 'FAILED' || reply?.state === 'CANCELLED') {
          setTerminal(true); setProgress(null); setPolling(false); setError(extractionError(reply.errorCode)); setStatus('Lượt trích xuất đã dừng.'); return;
        }
        if (Date.now() - lastWorkflowCheck >= 5000
          && (reply?.state !== 'RUNNING' || Date.now() - started >= 5000)) {
          lastWorkflowCheck = Date.now();
          const workflow = await readExtractionWorkflow(workflowId);
          if (epoch !== generation.current) return;
          setProgress(workflow.progress);
          if (workflow.state === 'FAILED' || workflow.state === 'CANCELLED') {
            setTerminal(true); setPolling(false); setError('Workflow đã dừng. Kiểm tra dịch vụ và thử trích xuất lại.');
            setStatus('Lượt trích xuất đã dừng.'); return;
          }
        }
        if (Date.now() - started > 10 * 60 * 1000) throw new Error('Đã chờ 10 phút. Bấm Kiểm tra kết quả để tiếp tục lượt này.');
        const slow = Date.now() - started >= 5000;
        setStatus(reply?.state === 'RUNNING'
          ? slow ? 'Tài liệu đang tiếp tục được trích xuất. Bạn không cần tải lại tệp.' : 'Đang trích xuất nội dung…'
          : slow ? 'Lượt này đang chờ xử lý. Hệ thống vẫn giữ yêu cầu của bạn.' : 'Đã nhận tài liệu, đang chờ xử lý…');
        // Poll quickly during the first seconds, then back off while the
        // parser/LLM is working. This keeps status fresh without generating
        // a second request for every worker round-trip.
        const elapsed = Date.now() - started;
        const delay = elapsed < 5000 ? 500 : Math.min(4000, 1200 + Math.floor((elapsed - 5000) / 5000) * 800);
        timer.current = setTimeout(() => void check(), delay);
      } catch (error) { if (epoch === generation.current) { setPolling(false); setError(message(error)); } }
    }
    void check();
  }
  async function extract() {
    if (busy || polling || !file || extracting.current) return;
    extracting.current = true;
    const epoch = generation.current;
    if (terminal) { ids.current.workflow = crypto.randomUUID(); setTaskId(''); setTerminal(false); }
    setBusy(true); setProgress(null); setError('');
    try {
      setStatus(cvId ? 'Đang gửi yêu cầu trích xuất…' : 'Đang tải tài liệu lên…');
      const documentId = cvId || await uploadDocument(file, role, ids.current.upload);
      if (epoch !== generation.current) return;
      setCvId(documentId);
      const workflowId = await extractDocument(documentId, ids.current.workflow);
      if (epoch !== generation.current) return;
      setTaskId(workflowId); poll(documentId, workflowId, epoch);
    } catch (error) { if (epoch === generation.current) setError(message(error)); }
    finally {
      extracting.current = false;
      if (epoch === generation.current) setBusy(false);
    }
  }
  function change(next: ReviewDocument) {
    if (busy || pendingSave) return;
    invalidate(); setData(next); setConfirmed(false); saved.current = false; ids.current.revision = crypto.randomUUID(); setError('');
    setStatus('Nội dung đã thay đổi. Xác nhận lại trước khi đối chiếu.');
  }
  async function confirm() {
    if (!data || !jobId || busy || saving.current) return;
    const normalized = { ...data, skills: data.skills.map(skill => skill.trim()).filter(Boolean) };
    const problem = reviewError(normalized);
    if (problem) { setError(problem); return; }
    const epoch = generation.current;
    saving.current = true; setBusy(true); setError('');
    try {
      let nextId = revisionId;
      if (!saved.current) {
        setPendingSave(true);
        nextId = await saveRevision(cvId, revisionId || jobId, normalized, ids.current.revision);
        if (epoch !== generation.current) return;
        setRevisionId(nextId); saved.current = true; setPendingSave(false);
      }
      await confirmRevision(nextId);
      if (epoch !== generation.current) return;
      setConfirmed(true); setStatus('Đã xác nhận nội dung. Sẵn sàng đối chiếu.');
    } catch (error) { if (epoch === generation.current) setError(message(error)); }
    finally { if (epoch === generation.current) { setBusy(false); saving.current = false; } }
  }
  return { role, file, name, cvId, taskId, jobId, data, revisionId, confirmed, busy, polling, progress, terminal, error, status, pendingSave,
    select, loadArtifact, extract, change, confirm, resume: () => { if (cvId && taskId) { generation.current++; clearTimeout(timer.current); poll(cvId, taskId, generation.current); } } };
}
export type DocumentInput = ReturnType<typeof useDocumentInput>;
