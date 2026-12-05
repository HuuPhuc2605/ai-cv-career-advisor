import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Clock3, FileText, History, LoaderCircle, RefreshCw, Search, ShieldCheck, Trash2 } from 'lucide-react';
import { listHistory, cachedHistory, extractionDetail, extractionList, revisionDetail, matchDetail, historyText, deleteHistoryDocument } from '../features/history/api';
import type { HistoryItem, HistoryTab } from '../features/history/api';
import { record, ApiError } from '../shared/api/client';
import { parseDocument, parseMatch } from '../features/matching/contracts';
import type { Career, MatchInput, MatchResult } from '../features/matching/contracts';
import { MatchingResults } from '../features/matching/MatchingResults';
import { careerLabel } from '../features/matching/career-labels';
import { ParsedCvSummary } from '../features/documents/ParsedCvSummary';
import type { ParsedArtifact } from '../shared/api/document-types';
import { jobStateLabels, jobStateLabel } from '../shared/job-status';
const date = (value: string) => new Date(value).toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' });
const message = (error: unknown) => error instanceof ApiError && error.status === 503
  ? 'Dịch vụ lịch sử chưa sẵn sàng. Vui lòng thử lại sau.'
  : error instanceof ApiError && error.status === 404 ? 'Không tìm thấy kết quả hoặc tài liệu không còn khả dụng.'
  : error instanceof Error ? error.message : 'Không tải được lịch sử. Vui lòng thử lại.';
type Detail = { item: HistoryItem; data?: Record<string, unknown>; result?: MatchResult; target?: string; reference?: Career;
  artifact?: ParsedArtifact; jdArtifact?: ParsedArtifact; superseded?: boolean; latestRevisionId?: string; state: string; jobId?: string };

export function HistoryPage({ onContinue, active=true }: { onContinue: (cv: ParsedArtifact, jd?: ParsedArtifact) => void; active?:boolean }) {
  const [tab, setTab] = useState<HistoryTab>('documents');
  const [query, setQuery] = useState('');
  const [search, setSearch] = useState('');
  const [kind, setKind] = useState('');
  const [status, setStatus] = useState('');
  const [reload, setReload] = useState(0);
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [detail, setDetail] = useState<Detail | null>(null);
  const [opening, setOpening] = useState(false);
  const [attempts, setAttempts] = useState<Awaited<ReturnType<typeof extractionList>> | null>(null);
  const generation = useRef(0);
  const wasActive=useRef(active);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  useEffect(()=>{if(active&&!wasActive.current)setReload(value=>value+1);wasActive.current=active;},[active]);
  useEffect(() => { const timer = setTimeout(() => setSearch(query), 300); return () => clearTimeout(timer); }, [query]);
  useEffect(() => {
    const epoch = ++generation.current;
    const cached=cachedHistory(tab,{q:search,kind,status});
    setBusy(!cached); setOpening(false); setError(''); if(cached){setItems(cached.items);setCursor(cached.nextCursor);}else{setItems([]);setCursor(null);} setDetail(null); setAttempts(null);
    listHistory(tab, { q: search, kind, status }).then(page => { if (epoch === generation.current) { setItems(page.items); setCursor(page.nextCursor); } })
      .catch(error => { if (epoch === generation.current) setError(message(error)); })
      .finally(() => { if (epoch === generation.current) setBusy(false); });
    return () => { generation.current++; };
  }, [tab, search, kind, status, reload]);
  useEffect(() => { if (detail) detailHeading.current?.focus(); }, [detail]);
  async function more() {
    if (!cursor || busy) return;
    const epoch = generation.current; setBusy(true); setError('');
    try { const page = await listHistory(tab, { q: search, kind, status }, cursor);
      if (epoch === generation.current) { setItems(old => [...old, ...page.items.filter(next => !old.some(item => item.id === next.id))]); setCursor(page.nextCursor); }
    } catch (error) { if (epoch === generation.current) setError(message(error)); }
    finally { if (epoch === generation.current) setBusy(false); }
  }
  async function removeDocument() {
    if (!detail || tab !== 'documents' || !window.confirm('Xóa CV/JD này khỏi lịch sử?')) return;
    setOpening(true); setError('');
    try { await deleteHistoryDocument(detail.item.id); setDetail(null); setAttempts(null); setReload(value => value + 1); }
    catch (error) { setError(message(error)); }
    finally { setOpening(false); }
  }
  async function revisionArtifact(id: string, filename: string): Promise<ParsedArtifact> {
    const r = await revisionDetail(id);
    if (r.revisionId !== id || typeof r.confirmed !== 'boolean' || typeof r.superseded !== 'boolean') throw new ApiError('Phiên bản lịch sử không hợp lệ.');
    return { cvId: historyText(r.cvId), jobId: historyText(r.parentId), taskId: '', revisionId: id,
      confirmed: r.confirmed, superseded: r.superseded, filename, data: record(r.data) };
  }
  async function open(item: HistoryItem, jobId?: string) {
    const epoch = ++generation.current; setOpening(true); setError('');
    try {
      let next: Detail;
      if (tab === 'documents') {
        if (!jobId && !item.jobId) { setDetail({ item, state: 'UPLOADED' }); setAttempts(null); return; }
        const r = await extractionDetail(item.id, jobId || item.jobId!);
        if (r.cvId !== item.id || r.jobId !== (jobId || item.jobId)) throw new ApiError('Kết quả không thuộc tài liệu đã chọn.');
        next = { item, state: historyText(r.state), jobId: historyText(r.jobId) };
        if (r.state === 'COMPLETED') {
          const data = record(record(r.result).extractedData);
          parseDocument(data, item.documentType!);
          next.data = data;
          next.artifact = { cvId: item.id, jobId: historyText(r.jobId), taskId: historyText(r.taskId), filename: item.filename, data };
          if (typeof r.latestRevisionId === 'string') {
            next.latestRevisionId = r.latestRevisionId;
            const saved = await revisionArtifact(r.latestRevisionId, item.filename);
            parseDocument(saved.data, item.documentType!);
            next.artifact = saved;
            next.superseded = saved.superseded;
          }
        }
        if (!jobId) {
          const list = await extractionList(item.id);
          if (epoch === generation.current) setAttempts(list);
        }
      } else {
        const r = await matchDetail(item.id);
        if (r.taskId !== item.id) throw new ApiError('Kết quả không thuộc lượt đối chiếu đã chọn.');
        const match = record(r.match);
        const cvId = historyText(r.cvRevisionId);
        const cv = await revisionArtifact(cvId, historyText(r.filename));
        const parsed = parseDocument(cv.data, 'cv');
        const input: MatchInput = { cvRevisionId: cvId, ...(r.jdRevisionId ? { jdRevisionId: historyText(r.jdRevisionId) } : { referenceId: historyText(r.referenceId) }) };
        const response = parseMatch(match, item.id, input, parsed);
        let jd: ParsedArtifact | undefined;
        if (input.jdRevisionId) { jd = await revisionArtifact(input.jdRevisionId, historyText(r.target)); parseDocument(jd.data, 'jd'); }
        next = { item, state: response.state, result: response.result || undefined, artifact: cv, jdArtifact: jd,
          superseded: response.superseded || cv.superseded || jd?.superseded, target: response.mode === 'career_reference' ? careerLabel(historyText(r.target)) : historyText(r.target) };
        if (response.result) {
          const rawResult = record(match.result);
          if (rawResult.reference != null) {
            const ref = record(rawResult.reference);
            if (['catalog', 'sample_jd'].includes(String(ref.sourceKind))) next.reference = {
              referenceId: historyText(r.referenceId), careerId: typeof ref.careerId === 'string' ? ref.careerId : '', title: historyText(ref.title),
              version: typeof ref.version === 'number' ? ref.version : 1, language: typeof ref.language === 'string' ? ref.language : 'unknown', sourceKind: ref.sourceKind as 'catalog' | 'sample_jd',
              sourceUri: historyText(ref.sourceUri), collectedAt: typeof ref.collectedAt === 'string' ? ref.collectedAt : '' };
          }
        }
      }
      if (epoch === generation.current) setDetail(next);
    } catch (error) { if (epoch === generation.current) setError(message(error)); }
    finally { if (epoch === generation.current) setOpening(false); }
  }
  return <div className="history-page">
    <div className="parser-intro"><div><span className="eyebrow">HỒ SƠ · DẤU MỐC · CƠ HỘI</span><h1>Mỗi lần chuẩn bị,<br />một bước tiến mới.</h1><p>Xem lại tài liệu và kết quả đối chiếu đã lưu trong tài khoản.</p></div><span className="parser-security"><ShieldCheck size={17} /> Chỉ bạn có quyền xem lịch sử này</span></div>
    {detail ? <>
      <button className="button plain history-back" onClick={() => { setDetail(null); setError(''); }}><ArrowLeft size={16} /> Trở lại danh sách</button>
      <section className="panel history-detail"><span className="eyebrow">{tab === 'documents' ? 'TÀI LIỆU ĐÃ LƯU' : 'LƯỢT ĐỐI CHIẾU ĐÃ LƯU'}</span>
        <h2 ref={detailHeading} tabIndex={-1}>{detail.item.filename}</h2><p>{date(detail.item.createdAt)} · {jobStateLabel(detail.state)}</p>
        {tab === 'documents' && <button className="button danger history-delete" disabled={opening} onClick={() => void removeDocument()}><Trash2 size={16} /> Xóa khỏi lịch sử</button>}
        <p className="caption">Bạn đang xem dữ liệu đã lưu. Mở lịch sử không chạy lại AI.</p>
        {detail.superseded && <p className="match-warning">Đầu vào đã có bản chỉnh sửa mới. Kết quả này được giữ để tham khảo, không áp dụng cho bản mới.</p>}
        {detail.latestRevisionId && <p className="caption">Nội dung bên dưới là bản trích xuất gốc. Khi tiếp tục, hệ thống dùng bản hiệu chỉnh đã lưu gần nhất.</p>}
        {detail.artifact && !detail.superseded && (tab === 'matches' || detail.item.documentType === 'cv') && <button className="button primary"
          onClick={() => onContinue(detail.artifact!, detail.jdArtifact)}><ArrowRight size={16} /> {tab === 'matches' ? 'Đối chiếu mới từ tài liệu này' : 'Tiếp tục với CV này'}</button>}
        {detail.item.documentType === 'jd' && <p className="caption">JD có thể được xem lại tại đây; mở một lượt đối chiếu cũ để dùng lại cặp CV và JD.</p>}
        {tab === 'documents' && attempts && <div className="history-attempts"><h3>Các lần trích xuất</h3>
          <p className="caption history-current-attempt">Đang xem: {attempts.items.find(a => a.jobId === detail.jobId) ? `${date(attempts.items.find(a => a.jobId === detail.jobId)!.createdAt)} · Lần ${attempts.items.find(a => a.jobId === detail.jobId)!.attempt + 1}` : 'lượt đã chọn'}</p>
          {attempts.items.map(attempt => <button className="button secondary" disabled={opening} aria-pressed={detail.jobId === attempt.jobId} key={attempt.jobId}
          onClick={() => void open(detail.item, attempt.jobId)}>{date(attempt.createdAt)} · {jobStateLabel(attempt.state)} · Lần {attempt.attempt + 1}</button>)}
          {attempts.nextCursor && <button className="button plain" disabled={opening} onClick={async () => {
            const epoch = generation.current; setOpening(true); setError('');
            try { const next = await extractionList(detail.item.id, attempts.nextCursor!); if (epoch === generation.current) setAttempts(old => old ? { items: [...old.items, ...next.items], nextCursor: next.nextCursor } : next); }
            catch (error) { if (epoch === generation.current) setError(message(error)); }
            finally { if (epoch === generation.current) setOpening(false); }
          }}>Xem thêm lần trích xuất</button>}</div>}
      </section>
      {detail.data && <section className="panel history-detail">{detail.item.documentType === 'cv' ? <ParsedCvSummary data={detail.data} filename={detail.item.filename} /> : <>
        <h2>Yêu cầu trong JD</h2>{parseDocument(detail.data, 'jd').requirements.map((r, index) => <details className="history-jd" key={index}><summary>{r.description}</summary>{r.evidence.map((e, i) => <blockquote key={i}>{e.quote}</blockquote>)}</details>)}</>}</section>}
      {detail.result && <MatchingResults result={detail.result} target={detail.target!} reference={detail.reference} />}
      {!detail.data && !detail.result && <p className="panel history-empty">Lượt này chưa có kết quả hoàn tất để xem. Bạn có thể quay lại danh sách và tải lại trạng thái.</p>}
    </> : <>
      <div className="history-toolbar"><div className="tabs" role="group" aria-label="Loại lịch sử">{(['documents', 'matches'] as HistoryTab[]).map(value => <button key={value} aria-pressed={tab === value} className={tab === value ? 'active' : ''}
        onClick={() => { setKind(''); setStatus(''); setQuery(''); setSearch(''); setTab(value); }}>{value === 'documents' ? 'Tài liệu CV / JD' : 'Kết quả đối chiếu'}</button>)}</div>
        <button className="button secondary" disabled={busy || opening} onClick={() => setReload(n => n + 1)}><RefreshCw size={16} /> Tải lại</button></div>
      <div className="panel history-filters">{tab === 'documents' && <label>Tìm tài liệu<span className="career-search"><Search size={16} /><input type="search" placeholder="Nhập tên tệp" value={query} maxLength={200} onChange={e => setQuery(e.target.value)} /></span></label>}
        <label>{tab === 'documents' ? 'Loại tài liệu' : 'Nguồn đối chiếu'}<select value={kind} onChange={e => setKind(e.target.value)}><option value="">Tất cả</option>{tab === 'documents' ? <><option value="cv">CV</option><option value="jd">JD</option></> : <><option value="specific_jd">CV với JD</option><option value="career_reference">CV với nghề mục tiêu</option></>}</select></label>
        <label>Trạng thái<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Tất cả trạng thái</option>{Object.entries(jobStateLabels).filter(([key]) => tab === 'documents' || key !== 'UPLOADED').map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select></label>
      </div>
      <div className="history-list">{items.map(item => <article className="panel history-row" key={item.id}><span className="history-icon">{tab === 'documents' ? <FileText size={23} /> : <History size={23} />}</span><div>
        <h2>{item.filename}</h2>{item.target && <p>{item.mode === 'career_reference' ? careerLabel(item.target) : item.target}</p>}<span className="caption">{item.documentType?.toUpperCase() || (item.mode === 'specific_jd' ? 'CV với JD' : 'CV với nghề')} · {date(item.createdAt)}</span></div>
        {item.score !== undefined && <strong className="history-score">{item.score.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}<small>/100</small></strong>}
        <span className={`badge ${item.state === 'COMPLETED' ? 'green' : item.state === 'FAILED' ? 'amber' : 'neutral'}`}>{jobStateLabel(item.state)}</span>
        <button className="button secondary" disabled={opening || busy} onClick={() => void open(item)}>Xem chi tiết <ArrowRight size={15} /></button></article>)}</div>
      {!busy && !error && !items.length && <div className="panel history-empty"><Clock3 size={32} /><h2>{search || kind || status ? 'Chưa có kết quả phù hợp' : 'Chưa có lịch sử'}</h2><p>{search || kind || status ? 'Thử thay đổi từ khóa hoặc bộ lọc.' : 'Tài liệu và các lượt đối chiếu sẽ xuất hiện ở đây sau khi bạn bắt đầu sử dụng.'}</p></div>}
      {cursor && <button className="button secondary history-more" disabled={busy || opening} onClick={() => void more()}>Xem thêm lịch sử</button>}
    </>}
    {(busy || opening) && <p className="history-loading" role="status"><LoaderCircle className="parser-spinner" size={18} /> {opening ? 'Đang mở kết quả đã lưu…' : 'Đang tải lịch sử…'}</p>}
    {error && <div className="match-error" role="alert">{error}<button className="button plain" disabled={busy || opening} onClick={() => detail ? void open(detail.item) : setReload(n => n + 1)}>Thử lại</button></div>}
  </div>;
}
