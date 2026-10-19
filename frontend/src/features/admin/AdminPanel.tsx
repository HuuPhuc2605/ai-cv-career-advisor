import { useEffect, useRef, useState } from 'react';
import { ShieldCheck, RefreshCw, Plus, ArrowLeft, Users, BookOpen, Activity } from 'lucide-react';
import { ApiError } from '../../shared/api/client';
import { access, adminRequest, audit, catalogs, overview, skills, users } from './api';
import type { Audit, Catalog, Page, Payload, Skill, Stats, UserRow } from './api';
import { CatalogForm, SkillForm } from './Forms';
import { adminNavigation } from './navigation';
import type { AdminSection } from './navigation';

const statuses = { draft: 'Bản nháp', approved: 'Đã duyệt', published: 'Đã xuất bản', withdrawn: 'Đã ngừng' };
const names: Record<string,string> = { user:'Tài khoản', parser:'Trích xuất', workflow:'Điều phối', matcher:'Đối chiếu', advisor:'Tư vấn AI',
  accounts:'Tài khoản', blocked:'Bị khóa', admins:'Admin hoạt động', references:'Nguồn đang xuất bản', drafts:'Bản nháp', skills:'Kỹ năng hoạt động',
  sessions:'Hội thoại', turns:'Lượt chat', jobs:'Trích xuất', workflows:'Phiên xử lý', runs:'Lượt đối chiếu',
  PENDING:'Chờ xử lý',RUNNING:'Đang xử lý',COMPLETED:'Hoàn thành',FAILED:'Thất bại',CANCELLED:'Đã hủy',PARSING:'Đang trích xuất',MATCHING:'Đang đối chiếu' };
type Confirmation = { title: string; note: string; execute: (reason: string) => Promise<unknown> };

export function AdminPanel({ tab, onBusyChange, onAccessDenied }: { tab: AdminSection; onBusyChange: (busy: boolean) => void; onAccessDenied: () => void }) {
  const [permission,setPermission] = useState<'checking'|'allowed'|'denied'>('checking');
  const [busy,setBusy] = useState(false), [error,setError] = useState(''), [notice,setNotice] = useState('');
  const [reload,setReload] = useState(0), [query,setQuery] = useState(''), [search,setSearch] = useState(''), [page,setPage] = useState(1);
  const [accountPage,setAccounts] = useState<Page<UserRow>>(), [catalogPage,setCatalogs] = useState<Page<Catalog>>(), [skillPage,setSkills] = useState<Page<Skill>>();
  const [stats,setStats] = useState<Stats[]>([]), [logs,setLogs] = useState<Audit[]>([]), [owner,setOwner] = useState<'user'|'matcher'>('user');
  const [before,setBefore] = useState<string>(), [nextCursor,setNextCursor] = useState<string|null>(null);
  const [confirm,setConfirm] = useState<Confirmation>(), [reason,setReason] = useState('');
  const [catalogEdit,setCatalogEdit] = useState<{ item?: Catalog; clone?: boolean }>(), [skillEdit,setSkillEdit] = useState<{ item?: Skill }>();
  const [unknownResult,setUnknownResult] = useState(false);
  const epoch = useRef(0);
  const confirmBox = useRef<HTMLDivElement>(null);
  const heading = adminNavigation.find(item => item.id === tab)!;
  useEffect(() => { onBusyChange(busy); }, [busy, onBusyChange]);
  useEffect(() => { if (permission === 'denied') onAccessDenied(); }, [permission, onAccessDenied]);
  function clearData() { setAccounts(undefined); setCatalogs(undefined); setSkills(undefined); setStats([]); setLogs([]); setCatalogEdit(undefined); setSkillEdit(undefined); setConfirm(undefined); }
  function failed(err: unknown, mutation = false) {
    if (err instanceof ApiError && err.status === 403) { clearData(); setPermission('denied'); }
    const uncertain = mutation && (!(err instanceof ApiError) || err.status === 0 || err.status >= 500);
    setUnknownResult(uncertain);
    setError(uncertain ? 'Chưa xác định kết quả. Hãy tải lại trạng thái trước khi thực hiện thao tác tiếp theo.' : err instanceof Error ? err.message : 'Không thể hoàn tất thao tác.');
  }
  useEffect(() => {
    const id = ++epoch.current; setBusy(true); setError('');
    const load = async () => {
      const rights = await access();
      if (id !== epoch.current) return;
      if (rights.role !== 'admin' || rights.blocked) { clearData(); setPermission('denied'); return; }
      setPermission('allowed');
      if (tab === 'overview') { const data = await overview(); if (id === epoch.current) setStats(data); }
      if (tab === 'users') { const data = await users(search,page); if (id === epoch.current) setAccounts(data); }
      if (tab === 'catalog' || tab === 'sample_jd') {
        const [data,skillData] = await Promise.all([catalogs(search,page,tab), skills('',1)]);
        if (id === epoch.current) { setCatalogs(data); setSkills(skillData); }
      }
      if (tab === 'audit') { const data = await audit(owner,before); if (id === epoch.current) { setLogs(data.items); setNextCursor(data.nextCursor); } }
      if (id === epoch.current) setUnknownResult(false);
    };
    void load().catch(err => { if (id === epoch.current) failed(err); }).finally(() => { if (id === epoch.current) setBusy(false); });
    return () => { epoch.current++; };
  }, [tab,search,page,reload,owner,before]);
  useEffect(() => { if (confirm) confirmBox.current?.focus(); }, [confirm]);
  async function mutate(action: () => Promise<unknown>) {
    setBusy(true); setError(''); setNotice('');
    try { await action(); setNotice('Đã lưu trên máy chủ.'); setConfirm(undefined); setReason(''); setCatalogEdit(undefined); setSkillEdit(undefined); setReload(n=>n+1); }
    catch (err) { failed(err,true); }
    finally { setBusy(false); }
  }
  function ask(value: Confirmation) { setReason(''); setConfirm(value); setNotice(''); }
  function transition(item: Catalog, action: 'approve'|'publish'|'withdraw') {
    ask({ title: action === 'approve' ? 'Duyệt nguồn tham chiếu?' : action === 'publish' ? 'Xuất bản nguồn tham chiếu?' : 'Ngừng sử dụng nguồn tham chiếu?',
      note: action === 'withdraw' ? 'Toàn bộ phiên bản của nguồn này sẽ không được chọn cho phiên mới. Lịch sử và phiên đã gắn nguồn được giữ.' : 'Kiểm tra yêu cầu, ngôn ngữ và nguồn trước khi xác nhận. Nội dung đã xuất bản sẽ được giữ bất biến.',
      execute: reason => adminRequest(`/catalog/${encodeURIComponent(item.id)}/${action}`,'POST',{expectedVersion:item.editVersion,reason}) });
  }
  const disabled = busy || unknownResult;
  if (permission === 'denied') return <section className="panel admin-denied"><ShieldCheck size={36}/><h1>Không có quyền quản trị</h1><p role="alert">Tài khoản hiện tại không có quyền Admin hoặc quyền vừa bị thu hồi.</p><p>Liên hệ người vận hành hệ thống để được cấp quyền phù hợp.</p></section>;
  const currentPage = tab === 'users' ? accountPage : catalogPage;
  return <div className="admin-area">
    <div className="page-heading"><div><span className="eyebrow">TRUNG TÂM QUẢN TRỊ</span><h1>{heading.title}</h1><p>{heading.description}</p></div>
      <button className="button secondary" disabled={busy} onClick={()=>setReload(n=>n+1)}><RefreshCw size={16}/> Tải lại trạng thái</button></div>
    {busy && <p role="status">Đang tải hoặc lưu dữ liệu quản trị…</p>}
    {error && <p className="match-error" role="alert">{error}</p>}
    {notice && <p className="form-message" role="status">{notice}</p>}
    {permission === 'allowed' && <>
    {confirm && <div ref={confirmBox} tabIndex={-1} className="panel admin-confirm" role="group" aria-label="Xác nhận thao tác quản trị"><h2>{confirm.title}</h2><p>{confirm.note}</p>
      <label>Lý do thao tác<input value={reason} maxLength={300} disabled={disabled} onChange={e=>setReason(e.target.value)} placeholder="Nêu lý do thực hiện thao tác này"/></label><p className="caption">Không nhập CV, nội dung chat hoặc thông tin bí mật vào lý do.</p>
      <div className="row"><button className="button" disabled={disabled||!reason.trim()} onClick={()=>void mutate(()=>confirm.execute(reason.trim()))}>Xác nhận</button><button className="button secondary" disabled={busy} onClick={()=>setConfirm(undefined)}>Hủy</button></div></div>}
    {tab === 'overview' && <><div className="admin-summary-grid">
      <div className="panel admin-summary"><span className="admin-summary-icon"><Users size={21}/></span><div><span>Tài khoản</span><strong>{stats.find(item=>item.service==='user')?.counts?.accounts?.toString() ?? '—'}</strong><small>Tổng tài khoản trong hệ thống</small></div></div>
      <div className="panel admin-summary"><span className="admin-summary-icon"><BookOpen size={21}/></span><div><span>Nguồn tham chiếu</span><strong>{stats.find(item=>item.service==='matcher')?.counts?.references?.toString() ?? '—'}</strong><small>Nguồn đang được xuất bản</small></div></div>
      <div className="panel admin-summary"><span className="admin-summary-icon"><Activity size={21}/></span><div><span>Dịch vụ phản hồi</span><strong>{stats.length ? `${stats.filter(item=>item.available).length}/${stats.length}` : '—'}</strong><small>Theo lần kiểm tra gần nhất</small></div></div>
      </div><div className="admin-section-heading"><h2>Tình trạng dịch vụ</h2><p>Thống kê được cập nhật khi tải lại trạng thái.</p></div><div className="admin-stat-grid">{stats.map(item=><section className="panel" key={item.service}><div className="panel-title"><h2>{names[item.service]}</h2><span className={`badge ${item.available?'neutral':''}`}>{item.available?'Có phản hồi':'Chưa sẵn sàng'}</span></div>
      {item.counts ? <dl>{Object.entries(item.counts).map(([key,value])=><div key={key}><dt>{names[key]||key}</dt><dd>{typeof value === 'number' ? value : Object.entries(value && typeof value==='object' ? value : {}).map(([state,n])=>`${names[state]||state}: ${String(n)}`).join(' · ')||'Chưa có lượt xử lý'}</dd></div>)}</dl> : <p role="status">Chưa tải được thống kê</p>}</section>)}</div></>}
    {['users','catalog','sample_jd'].includes(tab) && <form className="admin-search" onSubmit={e=>{e.preventDefault();setPage(1);setSearch(query);}}><label>Tìm kiếm<input value={query} maxLength={120} onChange={e=>setQuery(e.target.value)} placeholder={tab==='users'?'Tên hoặc email':'Tên nguồn tham chiếu'}/></label><button className="button secondary" disabled={busy}>Tìm kiếm</button></form>}
    {tab === 'users' && <section className="panel"><h2>Danh sách tài khoản</h2><p>Khóa chặn yêu cầu tiếp theo, kể cả token còn hạn. Tác vụ đã nhận có thể tiếp tục.</p><p className="caption admin-table-hint">Vuốt ngang bảng để xem thêm thao tác.</p><div className="admin-table-wrap"><table><thead><tr><th>Tài khoản</th><th>Vai trò</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{accountPage?.items.map(item=><tr key={item.id}><td><strong>{item.fullName||'Chưa đặt tên'}</strong><small>{item.email}</small></td><td>{item.role==='admin'?'Admin':'Người dùng'}</td><td>{item.blocked?'Đã khóa':'Hoạt động'}</td><td><div className="admin-actions">
      <button className="button secondary" disabled={disabled} onClick={()=>ask({title:item.blocked?'Mở khóa tài khoản?':'Khóa tài khoản?',note:`${item.email}. Chặn yêu cầu tiếp theo; tác vụ đang chạy có thể tiếp tục. Không thể tự khóa hoặc khóa Admin hoạt động cuối cùng.`,execute:reason=>adminRequest(`/users/${item.id}`,'PUT',{role:item.role,blocked:!item.blocked,expectedVersion:item.version,reason})})}>{item.blocked?'Mở khóa':'Khóa'}</button>
      <button className="button plain" disabled={disabled} onClick={()=>ask({title:item.role==='admin'?'Thu hồi quyền Admin?':'Cấp quyền Admin?',note:`${item.email}. Quyền mới có hiệu lực với yêu cầu tiếp theo. Hệ thống luôn giữ ít nhất một Admin hoạt động.`,execute:reason=>adminRequest(`/users/${item.id}`,'PUT',{role:item.role==='admin'?'user':'admin',blocked:item.blocked,expectedVersion:item.version,reason})})}>{item.role==='admin'?'Thu hồi Admin':'Cấp Admin'}</button></div></td></tr>)}</tbody></table></div>{accountPage?.total===0&&<p>Không có tài khoản phù hợp.</p>}</section>}
    {(tab === 'catalog'||tab === 'sample_jd') && <>
      <section className="panel"><div className="panel-title"><h2>{tab==='catalog'?'Nguồn tiêu chí nghề':'JD mẫu'}</h2><button className="button" disabled={disabled} onClick={()=>setCatalogEdit({})}><Plus size={16}/> Tạo bản nháp</button></div>
      <p>Nháp → Duyệt → Xuất bản. Thay đổi nguồn đã xuất bản bằng phiên bản mới.</p>
      {catalogEdit && <CatalogForm key={`${catalogEdit.item?.id||'new'}-${catalogEdit.clone}`} item={catalogEdit.item} clone={catalogEdit.clone} kind={tab} disabled={disabled} availableSkills={skillPage?.items||[]} onCancel={()=>setCatalogEdit(undefined)} onSave={(payload: Payload)=>ask({title:'Lưu bản nháp?',note:'Bản nháp chưa được dùng cho matching. Lưu thành công mới cập nhật trạng thái.',execute:reason=>adminRequest(catalogEdit.item&&!catalogEdit.clone?`/catalog/${encodeURIComponent(catalogEdit.item.id)}`:'/catalog',catalogEdit.item&&!catalogEdit.clone?'PUT':'POST',{payload,reason,...(catalogEdit.item&&!catalogEdit.clone?{expectedVersion:catalogEdit.item.editVersion}:{})})})}/>}
      <div className="admin-list">{catalogPage?.items.map(item=><article key={item.id}><div><span className="badge neutral">{statuses[item.status]} · v{item.version}</span><h3>{item.payload.title}</h3><p className="caption">{item.payload.careerId} · {item.payload.language.toUpperCase()} · {item.payload.requirements.length} tiêu chí</p><details><summary>Xem nguồn và tiêu chí</summary><p>{item.payload.sourceUri}</p><p>{new Date(item.payload.collectedAt).toLocaleString('vi-VN')} · {item.payload.level}</p><ul>{item.payload.requirements.map((r,i)=><li key={i}>{item.criteria[i]}{r.skillId?` · ${r.skillId} · ${r.relationType}`:''}</li>)}</ul></details></div><div className="admin-actions">
        {item.status==='draft'&&<><button className="button secondary" disabled={disabled} onClick={()=>setCatalogEdit({item})}>Sửa nháp</button><button className="button" disabled={disabled} onClick={()=>transition(item,'approve')}>Duyệt</button></>}
        {item.status==='approved'&&<button className="button" disabled={disabled} onClick={()=>transition(item,'publish')}>Xuất bản</button>}
        {['approved','published'].includes(item.status)&&<button className="button secondary" disabled={disabled} onClick={()=>transition(item,'withdraw')}>Ngừng sử dụng</button>}
        <button className="button plain" disabled={disabled} onClick={()=>setCatalogEdit({item,clone:true})}>Tạo phiên bản mới</button></div></article>)}</div>{catalogPage?.total===0&&<p>Chưa có nguồn phù hợp. Tạo bản nháp để bắt đầu kiểm duyệt.</p>}</section>
      {tab==='catalog'&&<section className="panel"><div className="panel-title"><h2>Kỹ năng</h2><button className="button secondary" disabled={disabled} onClick={()=>setSkillEdit({})}><Plus size={16}/> Thêm kỹ năng</button></div><p>Quan hệ nghề–kỹ năng được chỉnh trong từng tiêu chí của bản nháp. Ngừng kỹ năng giữ nguyên snapshot đã xuất bản.</p>
        {skillEdit&&<SkillForm key={skillEdit.item?.id||'new'} item={skillEdit.item} disabled={disabled} onCancel={()=>setSkillEdit(undefined)} onSave={payload=>ask({title:'Lưu kỹ năng?',note:'Các nguồn đã xuất bản vẫn giữ tên và tiêu chí cũ. Tạo phiên bản nguồn mới để áp dụng thay đổi.',execute:reason=>adminRequest(skillEdit.item?`/skills/${encodeURIComponent(skillEdit.item.id)}`:'/skills',skillEdit.item?'PUT':'POST',{payload,reason,...(skillEdit.item?{expectedVersion:skillEdit.item.version}:{})})})}/>}
        <SkillList initial={skillPage} disabled={disabled} onEdit={item=>setSkillEdit({item})} onError={failed}/></section>}
    </>}
    {currentPage&&['users','catalog','sample_jd'].includes(tab)&&<div className="admin-pagination"><button className="button secondary" disabled={busy||page===1} onClick={()=>setPage(n=>n-1)}>Trước</button><span>Trang {page} · {currentPage.total} mục</span><button className="button secondary" disabled={busy||page*currentPage.limit>=currentPage.total} onClick={()=>setPage(n=>n+1)}>Sau</button></div>}
    {tab==='audit'&&<section className="panel"><h2>Thao tác gần đây</h2><label>Nguồn nhật ký<select disabled={busy} value={owner} onChange={e=>{setOwner(e.target.value==='user'?'user':'matcher');setBefore(undefined);setLogs([]);}}><option value="user">Tài khoản</option><option value="matcher">Danh mục & JD mẫu</option></select></label><p>Chỉ metadata thao tác; không chứa CV hoặc nội dung chat. Nhật ký không sửa được qua giao diện.</p>
      <div className="admin-list">{logs.map(log=><article key={log.id}><div><strong>{log.action}</strong><p>{new Date(log.createdAt).toLocaleString('vi-VN')}</p><p className="caption">Admin: {log.actor}<br/>Đối tượng: {log.target}</p><details><summary>Chi tiết thay đổi</summary><pre>{JSON.stringify(log.changes,null,2)}</pre></details></div></article>)}</div>{!busy&&!error&&logs.length===0&&<p>Chưa có nhật ký ở nguồn này.</p>}
      <div className="admin-pagination"><button className="button secondary" disabled={busy||!before} onClick={()=>setBefore(undefined)}><ArrowLeft size={15}/> Mới nhất</button><button className="button secondary" disabled={busy||!nextCursor} onClick={()=>setBefore(nextCursor||undefined)}>Cũ hơn</button></div></section>}
    </>}
  </div>;
}

function SkillList({initial,disabled,onEdit,onError}:{initial?:Page<Skill>;disabled:boolean;onEdit:(s:Skill)=>void;onError:(e:unknown)=>void}) {
  const [data,setData]=useState(initial),[q,setQ]=useState(''),[loading,setLoading]=useState(false);
  useEffect(()=>setData(initial),[initial]);
  async function load(page:number) { setLoading(true);try{setData(await skills(q,page));}catch(e){onError(e);}finally{setLoading(false);} }
  return <><form className="admin-search" onSubmit={e=>{e.preventDefault();void load(1);}}><label>Tìm kỹ năng<input value={q} maxLength={120} onChange={e=>setQ(e.target.value)}/></label><button className="button secondary" disabled={disabled||loading}>Tìm kỹ năng</button></form><div className="admin-skill-list">{data?.items.map(s=><div key={s.id}><strong>{s.name}</strong><small>{s.id} · {s.disabled?'Đã ngừng':'Hoạt động'}</small><button className="button plain" disabled={disabled||loading} onClick={()=>onEdit(s)}>Chỉnh sửa kỹ năng</button></div>)}</div><div className="admin-pagination"><button className="button secondary" disabled={disabled||loading||!data||data.page<=1} onClick={()=>void load((data?.page||1)-1)}>Kỹ năng trước</button><span>{data?.total??0} kỹ năng</span><button className="button secondary" disabled={disabled||loading||!data||data.page*data.limit>=data.total} onClick={()=>void load((data?.page||1)+1)}>Kỹ năng sau</button></div></>;
}
