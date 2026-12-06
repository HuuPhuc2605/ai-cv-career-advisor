import { useEffect, useRef, useState } from 'react';
import { record } from '../../shared/api/client';
import { deleteGithubJobs } from '../cv-builder/api';
import { call, errorMessage, getCvs, getJob, getJobStatus, getJobs, getPreview, getRepos, getStatus, startLink } from './api';
import type { Callback, Job, Preview, Status } from './api';
import { useCursorPrefetch } from '../../shared/hooks/useCursorPrefetch';
const roles = { mine:'Tôi thực hiện', partial:'Tôi tham gia một phần', unsure:'Chưa chắc', notmine:'Không phải phần của tôi' };
const levels: Record<string,string> = {technology:'Công nghệ xuất hiện',implementation:'Có triển khai liên quan',contribution:'Có đóng góp liên quan'};
const states: Record<string,string> = {QUEUED:'Đang chờ thu thập',RUNNING:'Đang thu thập',REVIEW:'Chờ bạn duyệt dữ liệu',GENERATING:'Đang tạo gợi ý',COMPLETED:'Đã tạo gợi ý',STOPPED:'Đã dừng — chỉ xem lịch sử'};
export function GithubPanel({ callback, onCallbackDone, onChat, active=true }: {callback?:Callback; onCallbackDone:()=>void; onChat:(id:string)=>void; active?:boolean}) {
  const [status,setStatus]=useState<Status>();
  const repoPages=useCursorPrefetch(getRepos,repo=>repo.repositoryId,15);
  const cvPages=useCursorPrefetch(getCvs,revision=>revision.id);
  const [selected,setSelected]=useState<number[]>([]), [cv,setCv]=useState('');
  const [jobs,setJobs]=useState<{id:string;state:string}[]>([]), [job,setJob]=useState<Job>();
  const [selectedJobs,setSelectedJobs]=useState<string[]>([]);
  const [choices,setChoices]=useState<Record<string,string>>({}), [segments,setSegments]=useState<string[]>([]);
  const [preview,setPreview]=useState<Preview>(), [approved,setApproved]=useState(false);
  const [busy,setBusy]=useState(false), [error,setError]=useState(''), [limited,setLimited]=useState(false);
  const [deleting,setDeleting]=useState<'job'|'selected'|'saved'|'all'|null>(null);
  const alive=useRef(true), callbackStarted=useRef(false), pendingJob=useRef<string | undefined>(undefined);
  const wasActive=useRef(active);
  const modal=useRef<HTMLDialogElement>(null);
  async function refresh() {
    const s=await getStatus(); if(!alive.current)return; setStatus(s);
    if(!s.configured)return;
    const jobsPromise=getJobs();
    if(s.connected) {
      const [items,r,options]=await Promise.all([jobsPromise,getRepos(),getCvs()]);
      if(alive.current){setJobs(items);setSelectedJobs(old=>old.filter(id=>items.some(item=>item.id===id)));repoPages.reset(r);setLimited(r.limited);cvPages.reset(options);}
    } else {
      const items=await jobsPromise;
      if(alive.current){setJobs(items);setSelectedJobs(old=>old.filter(id=>items.some(item=>item.id===id)));repoPages.reset({items:[],limited:false});cvPages.reset({items:[],limited:false});setSelected([]);}
    }
  }
  async function run(task:()=>Promise<void>) {setBusy(true);setError('');try{await task();}catch(e){if(alive.current)setError(errorMessage(e));}finally{if(alive.current)setBusy(false);}}
  useEffect(()=>{alive.current=true;
    void run(async()=>{
      if(callback && !callbackStarted.current){callbackStarted.current=true;try{await call('/callback','POST',callback);}finally{onCallbackDone();}}
      await refresh();
    });return()=>{alive.current=false;};
  },[]);
  useEffect(()=>{if(active&&wasActive.current===false)void refresh().catch(e=>{if(alive.current)setError(errorMessage(e));});wasActive.current=active;},[active]);
  useEffect(()=>{
    if(!job || !['QUEUED','RUNNING','GENERATING'].includes(job.state))return;
    let inFlight=false;
    const timer=window.setInterval(()=>{if(inFlight)return;inFlight=true;void getJobStatus(job.id).then(async summary=>{
      if(!alive.current)return;
      if(['QUEUED','RUNNING','GENERATING'].includes(summary.state)){
        const repoStatuses=new Map(summary.repos.map(repo=>[repo.repositoryId,repo]));
        setJob(current=>current?{...current,state:summary.state,usable:summary.usable,
          repos:current.repos.map(repo=>({...repo,...repoStatuses.get(repo.repositoryId)}))}:current);
      }else setJob(await getJob(job.id));
    }).catch(e=>{if(alive.current)setError(errorMessage(e));}).finally(()=>{inFlight=false;});},1500);
    return()=>window.clearInterval(timer);
  },[job?.id,job?.state]);
  function showMoreRepos() { repoPages.revealNext(); }
  useEffect(()=>{if(deleting)modal.current?.showModal();else modal.current?.close();},[deleting]);
  function invalidate(){setPreview(undefined);setApproved(false);}
  const completedRepos=job?.repos.filter(repo=>repo.state==='COMPLETED').length||0;
  const githubProgress=job&&job.repos.length?Math.round(completedRepos/job.repos.length*100):null;
  async function open(id:string){await run(async()=>{const j=await getJob(id);if(alive.current){setJob(j);setChoices({});setSegments([]);invalidate();}});}
  const editable=!!status?.connected && !!job?.usable && ['REVIEW','COMPLETED'].includes(job.state);
  return <section className="github-panel">
    <div className="page-heading"><div><span className="eyebrow">BẰNG CHỨNG DỰ ÁN</span><h1>Đối chiếu GitHub với CV</h1><p>Tìm phần kinh nghiệm bạn có thể đã bỏ sót. Mọi gợi ý cần bạn kiểm tra và tự sao chép.</p></div></div>
    {error && <p role="alert" className="match-error">{error}</p>}
    {!status && !error && <p role="status">Đang kiểm tra liên kết…</p>}
    {status && !status.configured && <div className="panel"><h2>Chưa cấu hình GitHub App</h2><p>Tính năng đã có giao diện; cần tạo App, điền cấu hình backend và áp migration GitHub trước khi liên kết thật.</p><p>Hướng dẫn: services/6.advisor_chatbot-service/docs/github-setup.md</p></div>}
    {status?.configured && <>
      <div className="panel github-toolbar"><div><h2>{status.connected?`Đã liên kết ${status.login}`:'Liên kết tài khoản GitHub'}</h2><p>App chỉ đọc repo được cấp quyền. Token tối đa 8 giờ; hết hạn cần liên kết lại.</p></div>
        {status.installationUrl && <a className="button secondary" href={status.installationUrl} target="_blank" rel="noreferrer">Cài App / cấp quyền repo</a>}
        <button className="button primary" disabled={busy} onClick={()=>void run(startLink)}>{status.connected?'Liên kết lại':'Liên kết GitHub'}</button>
        <button className="button secondary" disabled={busy} onClick={()=>void run(refresh)}>Tải lại repo và CV</button>
        {status.connected && <button className="button plain" disabled={busy} onClick={()=>void run(async()=>{await call('/connection','DELETE');await refresh();if(job)setJob(await getJob(job.id));})}>Ngắt liên kết, giữ lịch sử</button>}
        <button className="button plain" disabled={busy} onClick={()=>setDeleting('all')}>Ngắt và xóa toàn bộ dữ liệu GitHub</button>
      </div>
      {status.connected && <div className="panel github-form"><h2>1. Chọn đầu vào</h2><label htmlFor="github-cv">CV đã xác nhận</label><select id="github-cv" value={cv} disabled={busy} onChange={e=>{setCv(e.target.value);pendingJob.current=undefined;}}><option value="">Chọn CV</option>{cvPages.items.map(c=><option key={c.id} value={c.id}>{c.label}</option>)}</select>
        {cvPages.moreAvailable&&<button className="button secondary" disabled={busy||cvPages.readyCount===0} onClick={()=>cvPages.revealNext()}>{cvPages.readyCount?'Xem thêm 20 CV':'Đang tải CV…'}</button>}
        {cvPages.error&&<button className="button secondary" onClick={cvPages.retry}>Thử tải tiếp danh sách CV</button>}
        <fieldset disabled={busy}><legend>Chọn tối đa 3 repo</legend>{repoPages.items.map(r=><label key={r.repositoryId} className="github-check"><input type="checkbox" checked={selected.includes(r.repositoryId)} disabled={!selected.includes(r.repositoryId)&&selected.length>=3} onChange={e=>{setSelected(old=>e.target.checked?[...old,r.repositoryId]:old.filter(id=>id!==r.repositoryId));pendingJob.current=undefined;}}/><span>{r.name} · {r.private?'Riêng tư':'Công khai'}</span></label>)}</fieldset>
        {repoPages.moreAvailable&&<button className="button secondary" disabled={busy||repoPages.loading&&!repoPages.readyCount} onClick={showMoreRepos}>{repoPages.readyCount?'Xem thêm 5 repo':repoPages.loading?'Đang tải repo…':'Tải thêm 5 repo từ GitHub'}</button>}
        {repoPages.error&&<button className="button secondary" onClick={repoPages.retry}>Thử tải tiếp danh sách repo</button>}
        {!repoPages.items.length && <p>Chưa thấy repo có quyền đọc. Cài App cho repo, kiểm tra phê duyệt của tổ chức rồi tải lại.</p>}{(limited||repoPages.limited) && <p className="warning-text">Danh sách đang bị giới hạn phân trang; chưa hiển thị toàn bộ repo.</p>}
        <p className="caption">Chốt commit khi bắt đầu. Đọc tối đa 50 tệp/128 KB mỗi tệp/2 MB mỗi repo; 20 commit và 10 PR gần nhất. JS/TS, Python, Java; không chạy mã. Thu thập có giới hạn 110 giây/lượt, không tính thời gian bạn duyệt.</p>
        <button className="button primary" disabled={busy||!cv||!selected.length} onClick={()=>void run(async()=>{pendingJob.current ||= crypto.randomUUID();const value=record(await call('/jobs','POST',{id:pendingJob.current,cvRevisionId:cv,repositoryIds:selected}));if(typeof value.id!=='string')throw new Error('Lượt đối chiếu không hợp lệ.');const j=await getJob(value.id);if(alive.current)setJob(j);pendingJob.current=undefined;setChoices({});setSegments([]);invalidate();await refresh();})}>Thu thập bằng chứng</button>
      </div>}
      <div className="panel github-form"><h2>Lịch sử đối chiếu</h2>{jobs.length>0&&<>
        <label className="cv-select-all"><input type="checkbox" checked={jobs.length>0&&selectedJobs.length===jobs.length} onChange={event=>setSelectedJobs(event.target.checked?jobs.map(item=>item.id):[])}/>Chọn tất cả ({jobs.length})</label>
        <div className="cv-collections">{jobs.map(j=><div className="cv-collection-row" key={j.id}><label><input type="checkbox" checked={selectedJobs.includes(j.id)} onChange={event=>setSelectedJobs(old=>event.target.checked?[...old,j.id]:old.filter(id=>id!==j.id))}/><span>{j.id.slice(0,8)}</span><span className="cv-collection-state">{states[j.state]||j.state}</span></label><button className="link-button" disabled={busy} onClick={()=>void open(j.id)}>Mở lượt</button></div>)}</div>
        <div className="cv-collection-actions"><button className="button secondary" disabled={busy||!selectedJobs.length} onClick={()=>setDeleting('selected')}>Xóa đã chọn ({selectedJobs.length})</button><button className="button danger" disabled={busy} onClick={()=>setDeleting('saved')}>Xóa tất cả lượt đã lưu</button></div>
      </>}{!jobs.length&&<p>Chưa có lượt đối chiếu.</p>}</div>
      {job && <div className="panel github-form"><div className="github-toolbar"><div><h2>{states[job.state]||job.state}</h2>{githubProgress!==null&&<div className="github-progress" role="progressbar" aria-label="Tiến độ đọc repo GitHub" aria-valuemin={0} aria-valuemax={100} aria-valuenow={githubProgress}><span style={{width:`${githubProgress}%`}} /><strong>Đã đọc {completedRepos}/{job.repos.length} repo · {githubProgress}%</strong></div>}</div><button className="button plain" disabled={busy} onClick={()=>void open(job.id)}>Cập nhật trạng thái</button><button className="button plain" disabled={busy} onClick={()=>setDeleting('job')}>Xóa lượt đối chiếu</button></div>
        {!status.connected && <p className="warning-text">Chỉ xem lịch sử. Nguồn đã ngắt không dùng cho gợi ý hoặc chat mới.</p>}
        {job.repos.map(repo=><article className="github-repo" key={repo.repositoryId}><h3>{repo.name}</h3><p>{repo.state==='COMPLETED'?'Đã thu thập trong phạm vi giới hạn':repo.state==='FAILED'?errorMessage(repo.error):'Đang chờ worker'}</p>{repo.sha&&<small>Commit: {repo.sha}</small>}
          {repo.scope&&<p className="caption">Đã đọc {repo.scope.files} tệp · {repo.scope.limited?'Kết quả một phần; có phần chưa đọc':'Lịch sử và loại tệp vẫn bị giới hạn theo phạm vi công bố'}</p>}
          {repo.state==='FAILED'&&status.connected&&job.usable&&<button className="button secondary" disabled={busy} onClick={()=>void run(async()=>{await call(`/jobs/${job.id}/retry?repositoryId=${repo.repositoryId}`,'POST');setJob(await getJob(job.id));setChoices({});setSegments([]);invalidate();})}>Thử lại repo này</button>}
          {repo.findings?.map(f=><div className="github-finding" key={f.id}><label className="github-check"><input type="checkbox" disabled={!editable||busy} checked={f.id in choices} onChange={e=>{setChoices(old=>{const next={...old};if(e.target.checked)next[f.id]='unsure';else delete next[f.id];return next;});invalidate();}}/><strong>{f.skill}</strong><span>{levels[f.level]}</span></label>
            <p>{f.coverage==='present'?'Có thuật ngữ liên quan trong CV — kiểm tra cách diễn đạt':'Chưa thấy trong CV đã chọn — cần kiểm tra diễn đạt tương đương'}</p><details><summary>Tham chiếu bằng chứng (không gửi Gemini)</summary><p>{f.path} · {repo.sha}</p><p>Quy tắc cục bộ chỉ phát hiện dấu hiệu, chưa xác minh năng lực hoặc toàn bộ tác giả.</p></details>
            {f.id in choices&&<label>Vai trò của bạn — thông tin tự khai<select disabled={!editable||busy} value={choices[f.id]} onChange={e=>{setChoices(old=>({...old,[f.id]:e.target.value}));invalidate();}}>{Object.entries(roles).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>}
          </div>)}
        </article>)}
        {editable&&<><h2>2. Chọn dữ liệu gửi Gemini</h2><p>Không gửi mã/diff, tên repo hoặc đường dẫn. Vai trò là thông tin tự khai. Chưa chắc/không phải phần của tôi chỉ nhận câu hỏi làm rõ, không viết câu khẳng định kinh nghiệm.</p>
          <fieldset disabled={busy}><legend>Đoạn CV — mặc định chưa chọn</legend>{job.segments.map(s=><label className="github-check" key={s.id}><input type="checkbox" checked={segments.includes(s.id)} onChange={e=>{setSegments(old=>e.target.checked?[...old,s.id]:old.filter(id=>id!==s.id));invalidate();}}/><span>{s.text}</span></label>)}</fieldset>
          {!!job.omittedSegments&&<p className="warning-text">{job.omittedSegments} đoạn CV không đưa vào lựa chọn vì vượt giới hạn hoặc có dấu hiệu thông tin nhạy cảm/mã.</p>}
          <button className="button secondary" disabled={busy||!Object.keys(choices).length} onClick={()=>void run(async()=>{const p=await getPreview(job.id,Object.entries(choices).map(([id,role])=>({id,role})),segments);if(alive.current){setPreview(p);setApproved(false);}})}>Xem chính xác dữ liệu dự kiến gửi</button>
        </>}
        {preview&&editable&&<div className="github-preview"><h3>Chỉ các mục này gửi Gemini</h3>{preview.payload.facts.map(f=><p key={f.id}>{f.skill} · {levels[f.level]} · {roles[f.role as keyof typeof roles]}</p>)}{preview.payload.cv.map(s=><blockquote key={s.id}>{s.text}</blockquote>)}<details><summary>Xem JSON chính xác</summary><pre>{preview.json}</pre></details>
          <label className="github-check"><input type="checkbox" checked={approved} disabled={busy} onChange={e=>setApproved(e.target.checked)}/>Tôi đồng ý gửi đúng dữ liệu trên tới Google Gemini để tạo gợi ý. Dữ liệu trích xuất vẫn có thể nhạy cảm.</label>
          <button className="button primary" disabled={busy||!approved} onClick={()=>void run(async()=>{await call(`/jobs/${job.id}/generate`,'POST',{hash:preview.hash});setJob(await getJob(job.id));invalidate();await refresh();})}>3. Tạo gợi ý từ gói đã duyệt</button><p className="caption">Thay lựa chọn cần duyệt lại. Ngắt liên kết không thu hồi yêu cầu đã gửi Gemini; kết quả về muộn sẽ bị chặn lưu.</p></div>}
        {job.result&&<div><h2>Gợi ý để bạn kiểm tra</h2>{job.result.blocks.map((b,i)=><article key={i}><p>{b.text}</p><small>Dẫn chứng: {b.citations.join(', ')||'Lời khuyên chung'}</small><button className="button plain" onClick={()=>void run(()=>navigator.clipboard.writeText(b.text))}>Sao chép</button></article>)}
          <button className="button primary" disabled={busy||!status.connected||!job.usable||job.state!=='COMPLETED'} onClick={()=>onChat(job.id)}>Chọn kết quả này làm ngữ cảnh chat</button></div>}
      </div>}
    </>}
    <dialog ref={modal} onCancel={()=>setDeleting(null)} className="github-dialog"><h2>Xóa dữ liệu GitHub?</h2><p>{deleting==='job'?`Xóa lượt này và toàn bộ ${job?.chatCount||0} cuộc chat dẫn xuất. Các câu hỏi khác trong những cuộc chat đó cũng sẽ bị xóa.`:deleting==='selected'?`Xóa ${selectedJobs.length} lượt đã chọn và các CV/chat dùng những lượt đó.`:deleting==='saved'?'Xóa mọi lượt GitHub đã lưu và các CV/chat dùng chúng?':'Ngắt liên kết, xóa mọi lượt GitHub và toàn bộ cuộc chat đã sử dụng chúng, kể cả câu hỏi khác trong những cuộc chat đó.'}</p><p>Không thể hoàn tác; thao tác này không xóa dữ liệu đã gửi khỏi hệ thống Gemini.</p><div className="github-toolbar"><button className="button secondary" disabled={busy} onClick={()=>setDeleting(null)}>Hủy</button><button className="button primary" disabled={busy} onClick={()=>void run(async()=>{if(deleting==='all')await call('/connection?purge=true','DELETE');else{const ids=deleting==='job'&&job?[job.id]:deleting==='selected'?selectedJobs:undefined;const result=record(await deleteGithubJobs(ids));if(typeof result.deleted!=='number')throw new Error('Phản hồi xóa GitHub không hợp lệ.');}setJob(undefined);setSelectedJobs([]);setDeleting(null);invalidate();await refresh();})}>Xác nhận xóa</button></div></dialog>
  </section>;
}
