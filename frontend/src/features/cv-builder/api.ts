import { apiClient, ApiError, record } from '../../shared/api/client';
export type ContactDetails = {phone:string;email:string;address:string;github:string;linkedin:string;website:string;other:string};
export type SkillEntry = {name:string;category:'programming_language'|'framework_technology'|'tool_other';source:'github'|'user';evidenceId?:string;evidenceLevel?:string;activityMonths?:number};
export type Profile = {accentColor:string;photoData:string;headlineDetails:string;name:string;contact:ContactDetails;targetRole:string;summary:string;experience:string;education:string;projects:string;achievements:string;languages:string;skills:SkillEntry[];language:'vi'|'en'};
export type Section = { id:string; title:string; content:string; citations:string[] };
export type Choice = { id:string; role:string };
export type Evidence = { id:string; skill:string; level:string; coverage:string; reason:string; cvSources:string[]; repositoryId:number; sha:string; repositoryName?:string; path?:string; activityMonths?:number };
export type Job = { id:string; state:string; kind:string; error_code?:string|null; input_version?:number };
export type RepoOption = {id:number;name:string};
export type RepoProjectSource = {repositoryId:number;name:string;sha:string;description:string;path:string;url:string};
export type { EvidenceLink, RepoEvidence } from './repoUses';
import type { RepoEvidence } from './repoUses';
import { parseRepoEvidence } from './repoUses';
export type RepositoryPage = {items:RepoOption[];nextCursor?:string;limited:boolean};
export type Draft = { id:string; github_job_id:string; version:number; profile:Profile; sections:Section[]; selections:Choice[];
  comparison:Evidence[]; projectSources:RepoProjectSource[]; repoEvidence?:RepoEvidence[]; approved_revision:string|null; jobs:Job[]; createdAt?:string; profile_hydrated?:boolean; hasCv:boolean };
export const emptyProfile:Profile = {accentColor:'#094CB2',photoData:'',headlineDetails:'',name:'',contact:{phone:'',email:'',address:'',github:'',linkedin:'',website:'',other:''},targetRole:'',summary:'',experience:'',education:'',projects:'',achievements:'',languages:'',skills:[],language:'vi'};
const options = { authenticated:true, gateway:true };
export const call = (path:string,method='GET',body?:unknown,workflowId='') => apiClient.request(path,{...options,method,body,...(workflowId?{headers:{'X-CV-Workflow-ID':workflowId}}:{})});
export type GithubCallback = { code: string; state: string };
/** Starts GitHub OAuth; only GitHub's authorize page is an accepted destination. */
export async function startGithubLink(){
  const url=new URL(string(record(await call('/github/link','POST')).url));
  if(url.origin!=='https://github.com'||url.pathname!=='/login/oauth/authorize')throw new ApiError('Địa chỉ liên kết không hợp lệ.');
  window.location.assign(url.href);
}
export const completeGithubLink = (callback:GithubCallback) => call('/github/callback','POST',callback);
/** purge=true also deletes every collected GitHub run and the CVs/chats derived from them. */
export const disconnectGithub = (purge:boolean) => call(`/github/connection${purge?'?purge=true':''}`,'DELETE');
export const deleteGithubJobs = (ids?:string[]) => call('/cv-builder/github-jobs','DELETE',ids?{ids}:undefined);
export function string(v:unknown):string { if(typeof v!=='string')throw new ApiError('Dữ liệu CV không hợp lệ.');return v; }
export function list(v:unknown):unknown[] {if(!Array.isArray(v)||v.length>500)throw new ApiError('Danh sách CV không hợp lệ.');return v;}
function job(v:unknown):Job {const r=record(v);return {id:string(r.id),state:string(r.state),kind:string(r.kind),error_code:r.error_code==null?null:string(r.error_code),input_version:typeof r.input_version==='number'?r.input_version:undefined};}
export function parseDraft(v:unknown):Draft {
  const r=record(v),p=record(r.profile);
  if(!Number.isSafeInteger(r.version)||typeof r.version!=='number'||r.version<1)throw new ApiError('Phiên bản không hợp lệ.');
  if(p.language!=null&&p.language!=='vi'&&p.language!=='en')throw new ApiError('Ngôn ngữ không hợp lệ.');
  const appearance={accentColor:string(p.accentColor??'#094CB2'),photoData:string(p.photoData??''),headlineDetails:string(p.headlineDetails??'')};
  if(!/^#[0-9a-f]{6}$/i.test(appearance.accentColor)||appearance.photoData.length>33000)throw new ApiError('Thiết kế CV không hợp lệ.');
  const rawContact=p.contact,contact=typeof rawContact==='string'?{...emptyProfile.contact,other:rawContact}:record(rawContact??{});
  const skills=list(p.skills??[]).map(value=>{const entry=record(value);if(!['programming_language','framework_technology','tool_other'].includes(string(entry.category))||!['github','user'].includes(string(entry.source)))throw new ApiError('Nhóm kỹ năng không hợp lệ.');return {name:string(entry.name),category:string(entry.category) as SkillEntry['category'],source:string(entry.source) as SkillEntry['source'],...(entry.evidenceId==null?{}:{evidenceId:string(entry.evidenceId)}),...(entry.evidenceLevel==null?{}:{evidenceLevel:string(entry.evidenceLevel)}),...(typeof entry.activityMonths==='number'?{activityMonths:entry.activityMonths}:{})};});
  return {id:string(r.id),github_job_id:string(r.github_job_id),version:r.version,...(typeof r.createdAt==='string'?{createdAt:r.createdAt}:typeof r.created_at==='string'?{createdAt:r.created_at}:{}),profile:{...appearance,name:string(p.name??''),contact:{phone:string(contact.phone??''),email:string(contact.email??''),address:string(contact.address??''),github:string(contact.github??''),linkedin:string(contact.linkedin??''),website:string(contact.website??''),other:string(contact.other??'')},targetRole:string(p.targetRole??''),summary:string(p.summary??''),experience:string(p.experience??''),education:string(p.education??''),projects:string(p.projects??''),achievements:string(p.achievements??''),languages:string(p.languages??''),skills,language:p.language==='en'?'en':'vi'},
    sections:list(r.sections).map(v=>{const s=record(v);return {id:string(s.id),title:string(s.title),content:string(s.content),citations:list(s.citations).map(string)};}),
    selections:list(r.selections).map(v=>{const s=record(v);return {id:string(s.id),role:string(s.role)};}),
    comparison:list(r.comparison).map(v=>{const e=record(v);if(typeof e.repositoryId!=='number')throw new ApiError('Repo không hợp lệ.');return {id:string(e.id),skill:string(e.skill),level:string(e.level),coverage:string(e.coverage),reason:string(e.reason),cvSources:list(e.cvSources).map(string),repositoryId:e.repositoryId,sha:string(e.sha)};}),
    projectSources:[],approved_revision:r.approved_revision==null?null:string(r.approved_revision),jobs:list(r.jobs).map(job),profile_hydrated:r.profile_hydrated===true,hasCv:r.cv!=null};
}
const evidenceCache=new Map<string,{expires:number;value:Record<string,unknown>}>();
let cacheOwner=apiClient.getSession()?.user.id;
apiClient.subscribe(()=>{const owner=apiClient.getSession()?.user.id;if(owner!==cacheOwner){cacheOwner=owner;evidenceCache.clear();}});
export async function read(id:string,workflowId=''){
  const raw=record(await call(`/cv-builder/drafts/${id}`,'GET',undefined,workflowId)),draft=parseDraft(raw);
  const jobId=string(raw.github_job_id),key=String(apiClient.getSession()?.user.id)+':'+jobId;
  const cached=evidenceCache.get(key);
  const details=cached&&cached.expires>Date.now()?cached.value:record(await call(`/github/jobs/${jobId}`,'GET',undefined,workflowId));
  if(evidenceCache.size>20)evidenceCache.clear();
  evidenceCache.set(key,{expires:Date.now()+30000,value:details});
  const findings=new Map<string,{repositoryName:string;path:string;activityMonths?:number}>();
  draft.projectSources=list(details.repos).flatMap(value=>{
    const repo=record(value),raw=repo.project;
    if(raw==null)return [];
    const project=record(raw),repositoryId=repo.repositoryId;
    if(typeof repositoryId!=='number'||!Number.isSafeInteger(repositoryId)||typeof project.description!=='string'||project.description.length>1400||typeof project.path!=='string'||project.path.length>500||typeof project.url!=='string'||project.url.length>2000||typeof project.sha!=='string'||! /^[0-9a-f]{40}$/i.test(project.sha))return [];
    let url:URL;try{url=new URL(project.url);}catch{return [];}
    if(url.protocol!=='https:'||url.hostname!=='github.com'||url.username||url.password)return [];
    return [{repositoryId,name:string(repo.name),sha:string(project.sha),description:project.description,path:project.path,url:url.toString()}];
  });
  for(const value of list(details.repos)){
    const repo=record(value);
    for(const value of list(repo.findings??[])){
      const fact=record(value);
      const dates=list(fact.references??[]).map(item=>record(item).date).filter((date):date is string=>typeof date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(date));
      const months=new Set(dates.map(date=>date.slice(0,7)));
      findings.set(string(fact.id),{repositoryName:string(repo.name),path:string(fact.path),...(months.size?{activityMonths:months.size}:{})});
    }
  }
  draft.repoEvidence=parseRepoEvidence(list(details.repos));
  draft.comparison=draft.comparison.map(f=>({...f,...findings.get(f.id)}));return draft;
}
export async function getJobStatus(id:string,workflowId=''){
  const r=record(await call(`/cv-builder/jobs/${id}/status`,'GET',undefined,workflowId));
  return {id:string(r.id),state:string(r.state),kind:string(r.kind),error_code:r.error_code==null?null:string(r.error_code),
    input_version:typeof r.input_version==='number'?r.input_version:undefined};
}
export async function loadOptions(){
  const [status,bootstrap] = await Promise.all([call('/github/status'),call('/cv-builder/bootstrap')]);
  const boot=record(bootstrap),cvs=boot.cvs,jobs=boot.jobs,drafts=boot.drafts;
  const s=record(status);
  const repositories:{id:number;name:string}[]=[];
  const cvItems=list(record(cvs).items).map(v=>{const r=record(v);return {id:string(r.revisionId),name:string(r.filename)};});
  return {connected:s.connected===true,configured:s.configured===true,repositories,
    login:typeof s.login==='string'?s.login:undefined,
    installationUrl:typeof s.installationUrl==='string'&&s.installationUrl.startsWith('https://github.com/')?s.installationUrl:undefined,
    cvs:cvItems,cvCursor:cvItems.length===20?cvItems.at(-1)?.id:undefined,
    collections:list(record(jobs).items).map(v=>{const r=record(v);return {id:string(r.id),state:string(r.state),createdAt:typeof r.createdAt==='string'?r.createdAt:typeof r.created_at==='string'?r.created_at:undefined};}),
    drafts:list(record(drafts).items).map(v=>{const r=record(v);return {id:string(r.id),name:typeof r.name==='string'?r.name:'CV chưa đặt tên',targetRole:typeof r.targetRole==='string'?r.targetRole:'',...(typeof r.createdAt==='string'?{createdAt:r.createdAt}:typeof r.created_at==='string'?{createdAt:r.created_at}:{})};})};
}
export async function loadRepositories(cursor?:string):Promise<RepositoryPage>{
  const query=cursor?`?cursor=${encodeURIComponent(cursor)}`:'';
  const page=record(await call(`/github/repositories${query}`));
  return {items:list(page.items).map(v=>{const r=record(v);if(typeof r.repositoryId!=='number')throw new ApiError('Invalid repository');return {id:r.repositoryId,name:string(r.name)};}),
    nextCursor:page.nextCursor==null?undefined:string(page.nextCursor),limited:page.limited===true};
}
export async function loadCvRevisions(before?:string){
  const page=record(await call(`/chat/contexts?kind=cv${before?`&before=${encodeURIComponent(before)}`:''}`));
  const items=list(page.items).map(value=>{const row=record(value);return {id:string(row.revisionId),name:string(row.filename)};});
  return {items,nextCursor:items.length===20?items.at(-1)?.id:undefined,limited:false};
}
export const getPdf=(id:string,workflowId='')=>apiClient.download(`/cv-builder/jobs/${id}/pdf`,workflowId?{'X-CV-Workflow-ID':workflowId}:undefined);
export async function previewPdf(id:string,body:{expectedVersion:number;profile:Profile;sections:Section[];selections:Choice[]},workflowId=''){
  const result=await apiClient.request(`/cv-builder/drafts/${id}/pdf-preview`,{...options,method:'POST',body,binary:true,...(workflowId?{headers:{'X-CV-Workflow-ID':workflowId}}:{})});
  if(!(result instanceof Blob))throw new ApiError('Bản xem trước không hợp lệ.');
  return result;
}
function filenamePart(value:string){
  return value.normalize('NFC').replace(/[\\/:*?"<>|\u0000-\u001f\u007f]/g,' ').replace(/\s+/g,' ').trim().replace(/[. ]+$/g,'').slice(0,80)||'CV';
}
export async function download(id:string,workflowId='',name='CV',targetRole=''){
  const blob=await getPdf(id,workflowId);
  const url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download=`${filenamePart(name)} - ${filenamePart(targetRole)}.pdf`;
  a.style.display='none';document.body.append(a);
  try{a.click();}finally{a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);}
}

