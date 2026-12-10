import { Fragment, useEffect, useRef, useState } from 'react';
import { ArrowUpRight, Eye, Github, LoaderCircle } from 'lucide-react';
import { ApiError, record } from '../../shared/api/client';
import { call, completeGithubLink, disconnectGithub, download, emptyProfile, getJobStatus, getPdf, loadCvRevisions, loadOptions, loadRepositories, previewPdf, read, startGithubLink, string } from './api';
import type { Draft, GithubCallback, Evidence, Profile, RepoProjectSource, Section, SkillEntry } from './api';
import { useCursorPrefetch } from '../../shared/hooks/useCursorPrefetch';
import { CvAppearance } from './CvAppearance';
import { CvLivePreview } from './CvLivePreview';
import { RepoPreparation } from './repoPreparation';
import { isCvProjectSection } from './projectIdentity';
import { applicationRoleLabel, applicationSentences, applicationSkillName, hasLegacySourceLine, hasNewUses, isRepoUses, meaningfulDescription, repoUseLines, resourceLabel, resourceSentence, usesHeading } from './repoUses';
import type { RepoEvidence } from './repoUses';
import { isActiveJobState, jobStateLabel } from '../../shared/job-status';
import './wizard.css';

const labels:Record<string,string>={present:'Đã có trong CV',not_found:'Chưa thấy trong CV',needs_clarification:'Cần xác nhận',not_applicable:'Chưa có CV để đối chiếu'};
const coverageClass:Record<string,string>={present:'present',not_found:'missing',needs_clarification:'review',not_applicable:'neutral'};
const levels:Record<string,string>={technology:'Có tên công nghệ',implementation:'Có triển khai',contribution:'Có đóng góp'};
const roles:Record<string,string>={mine:'Tôi thực hiện',partial:'Tôi tham gia một phần',unsure:'Chưa chắc',notmine:'Không phải phần của tôi'};
function groupEvidence(items:Evidence[]){
  const groups=new Map<string,{id:string;name:string;sha:string;items:Evidence[]}>();
  for(const item of items){
    const id=`${item.repositoryId}:${item.sha}`;
    const group=groups.get(id)||{id,name:item.repositoryName||`Repo #${item.repositoryId}`,sha:item.sha,items:[]};
    group.items.push(item);groups.set(id,group);
  }
  return [...groups.values()];
}
function fileName(path:string){return path.split(/[\\/]/).filter(Boolean).at(-1)||path;}
function formatDateTime(value?:string){
  if(!value)return 'Chưa có ngày giờ';
  const date=new Date(value);
  if(Number.isNaN(date.getTime()))return 'Ngày giờ chưa xác định';
  return new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short'}).format(date);
}
function repoProgress(value:Record<string,unknown>):number|null{
  if(!Array.isArray(value.repos)||!value.repos.length)return null;
  const completed=value.repos.filter(item=>record(item).state==='COMPLETED').length;
  return Math.round(completed/value.repos.length*100);
}
function skillCategory(name:string):SkillEntry['category']{
  const value=name.toLowerCase();
  if(['java','javascript','typescript','python','php','ruby','go','rust','kotlin','swift','sql','c','c++','c#'].includes(value))return 'programming_language';
  if(['git','docker','linux','postman','vscode','maven','gradle','npm','yarn','jenkins','github actions'].includes(value))return 'tool_other';
  return 'framework_technology';
}
function repoSkills(items:Evidence[],choices:Record<string,string>):SkillEntry[]{
  const rank={technology:0,implementation:1,contribution:2},best=new Map<string,Evidence>();
  for(const item of items.filter(value=>['mine','partial'].includes(choices[value.id])&&['technology','implementation','contribution'].includes(value.level))){
    const key=item.skill.toLowerCase(),current=best.get(key);
    if(!current||(rank[item.level as keyof typeof rank]??0)>(rank[current.level as keyof typeof rank]??0))best.set(key,item);
  }
  return [...best.values()].map(item=>({name:item.skill,category:skillCategory(item.skill),source:'github',evidenceId:item.id,evidenceLevel:item.level,...(item.activityMonths?{activityMonths:item.activityMonths}:{})}));
}
function mergeRepoSkills(profile:Profile,items:Evidence[],choices:Record<string,string>):Profile{
  const github=repoSkills(items,choices);
  const githubNames=new Set(github.map(skill=>skill.name.toLowerCase()));
  // A repository-confirmed entry must win over a same-named user entry so
  // the selected skill keeps its evidenceId/evidenceLevel in the draft.
  const candidates=[...profile.skills.filter(skill=>skill.source==='user'&&!githubNames.has(skill.name.toLowerCase())),...github];
  const unique=new Map<string,SkillEntry>();
  for(const skill of candidates){
    const key=skill.name.trim().toLowerCase();
    if(key&&!unique.has(key))unique.set(key,skill);
  }
  return {...profile,skills:[...unique.values()]};
}
const localizedSectionTitles:Record<string,[string,string]>={
  summary:['Introduction','Giới thiệu bản thân'],experience:['Work experience','Kinh nghiệm làm việc'],
  education:['Education','Học vấn'],projects:['Featured projects','Dự án nổi bật'],
  achievements:['Achievements and activities','Thành tích và hoạt động'],languages:['Languages','Ngoại ngữ'],
  skills:['Skills','Kỹ năng'],
};
function localizedSection(section:Section,language:Profile['language']):Section{
  let key='';
  if(section.id.startsWith('profile-'))key=section.id.slice('profile-'.length);
  else if(section.id.startsWith('preserved-user-'))key=section.id.slice('preserved-user-'.length);
  if(localizedSectionTitles[key]){
    const [en,vi]=localizedSectionTitles[key];return {...section,title:language==='en'?en:vi};
  }
  if(section.id==='confirmed-github-selection'||section.id==='restored-github-selection')
    return {...section,title:language==='en'?'Project skills':'Kỹ năng từ dự án'};
  if(section.id.startsWith('repo-project-'))
    return {...section,title:language==='en'?'Featured projects':'Dự án nổi bật'};
  return section;
}
function splitLegacySections(profile:Profile,sections:Section[]):Section[]{
  const english=profile.language==='en';
  const fields:[keyof Profile,string,string][]=[
    ['summary','Introduction','Giới thiệu bản thân'],['experience','Work experience','Kinh nghiệm làm việc'],
    ['education','Education','Học vấn'],['projects','Featured projects','Dự án nổi bật'],
    ['achievements','Achievements and activities','Thành tích và hoạt động'],['languages','Languages','Ngoại ngữ'],
    ['skills','Skills','Kỹ năng'],
  ];
  const hasContactContent=Object.values(profile.contact).some(value=>value.trim().length>0);
  const hasStructuredContent=Boolean(profile.name.trim()||profile.targetRole.trim()||hasContactContent)||fields.some(([field])=>{
    const raw=profile[field];
    return Array.isArray(raw)?raw.length>0:typeof raw==='string'&&raw.trim().length>0;
  });
  // Older drafts may already contain the full raw CV as `original-*` or
  // `preserved-*`. Keep it only when no structured profile content exists;
  // otherwise it duplicates the fields shown in the editable tabs.
  let result=hasStructuredContent
    ? sections.filter(section=>!section.id.startsWith('original-')&&!section.id.startsWith('preserved-'))
    : sections;
  for(const [field,en,vi] of fields){
    const raw=profile[field];
    const value=field==='skills'&&Array.isArray(raw)?raw.map(skill=>skill.name).join(', '):typeof raw==='string'?raw:'';
    if(!value.trim()||result.some(section=>section.citations.includes(`user:${field}`)))continue;
    if(result.length>=30)break;
    result=[...result,{id:`profile-${field}`,title:english?en:vi,content:value,citations:[`user:${field}`]}];
  }
  return result.map(section=>localizedSection(section,profile.language));
}
function repoProjectSections(items:Evidence[],choices:Record<string,string>,language:Profile['language'],existing:Section[]=[],sources:RepoProjectSource[]=[],evidence:RepoEvidence[]=[]):Section[]{
  const groups=new Map<number,Evidence[]>();
  for(const fact of items){if(!['mine','partial'].includes(choices[fact.id])||!['technology','implementation','contribution'].includes(fact.level))continue;const group=groups.get(fact.repositoryId)||[];group.push(fact);groups.set(fact.repositoryId,group);}
  return [...groups].flatMap(([id,facts])=>{
    const sectionId=`repo-project-${id}`,citations=facts.map(f=>`github:${f.id}`);
    const saved=existing.find(section=>section.id===sectionId);
    const project=sources.find(source=>source.repositoryId===id);
    const en=language==='en',name=facts[0].repositoryName||`Repo #${id}`;
    const title=en?'Featured projects':'Dự án nổi bật';
    const skills=[...new Set(facts.map(f=>f.skill))];
    const features:Record<string,string>=en?{api:'API endpoints',testing:'automated tests',database:'database operations',authentication:'authentication',caching:'caching'}:{api:'các API',testing:'kiểm thử tự động',database:'thao tác cơ sở dữ liệu',authentication:'xác thực',caching:'bộ nhớ đệm'};
    // Functional areas come from route/controller evidence; a README that only repeats the title is dropped.
    const readme=meaningfulDescription(project?.description,name);
    const bullets=repoUseLines(id,existing,saved);
    const repoEvidence=evidence.find(item=>item.repositoryId===id),roles=facts.map(f=>({...f,role:choices[f.id]}));
    const resources=bullets.length?'':resourceSentence(repoEvidence,roles,language);
    // Where brokers/databases are applied, until generated bullets (which already carry them) exist.
    const applied=bullets.length?[]:applicationSentences(repoEvidence,roles,language);
    const description=readme||(resources||applied.length?'':
      (en?'README content was unavailable. Add a factual description of the project and its main functions.':'Chưa đọc được mô tả đủ căn cứ từ README. Hãy bổ sung dự án làm gì và các chức năng chính.'));
    const technologies=skills.filter(skill=>!features[skill]);
    const languages=technologies.filter(skill=>skillCategory(skill)==='programming_language');
    const other=technologies.filter(skill=>skillCategory(skill)!=='programming_language');
    const content=[name,...(description?[description]:[]),...(resources?[resources]:[]),...applied,
      ...(bullets.length?[usesHeading(language),...bullets]:[]),
      ...(languages.length?[`${en?'Languages':'Ngôn ngữ'}: ${languages.join(', ')}`]:[]),
      ...(other.length?[`${en?'Technologies / tools':'Công nghệ / công cụ'}: ${other.join(', ')}`]:[]),
      ...(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(name)?[`GitHub: https://github.com/${name}`]:[])].join('\n');
    // Keep the user's edited text unless new bullets arrived, the evidence selection changed, or it
    // still has the old README source line (evidence now lives in the review panel instead).
    const unchanged=Boolean(saved&&!hasNewUses(id,existing,saved)&&!hasLegacySourceLine(saved.content)&&saved.title===title&&
      JSON.stringify(saved.citations)===JSON.stringify(citations)&&(!resources||saved.content.includes(resources))&&
      applied.every(sentence=>saved.content.includes(sentence)));
    return [unchanged?saved!:{id:sectionId,title,content,citations}];
  });
}
function isCustomSection(section:Section){
  return section.id.startsWith('user-custom-')||section.citations.includes('user:custom');
}
type BuilderStep = 1 | 2 | 3;

export function CvBuilderPanel({githubCallback,onGithubCallbackDone,active=true}:{githubCallback?:GithubCallback;onGithubCallbackDone?:()=>void;active?:boolean}){
  const callbackStarted=useRef(false);
  const [purging,setPurging]=useState(false);
  const [options,setOptions]=useState<Awaited<ReturnType<typeof loadOptions>>>();
  const repos=useCursorPrefetch(loadRepositories,repo=>repo.id,15);
  const cvs=useCursorPrefetch(loadCvRevisions,revision=>revision.id);
  const [selected,setSelected]=useState<number[]>([]),[collection,setCollection]=useState(''),[cv,setCv]=useState('');
  const [collectionProgress,setCollectionProgress]=useState<number|null>(null);
  const [selectedCollections,setSelectedCollections]=useState<string[]>([]);
  const [pdfUrl,setPdfUrl]=useState<string>();
  useEffect(()=>()=>{if(pdfUrl)URL.revokeObjectURL(pdfUrl);},[pdfUrl]);
  const [draft,setDraft]=useState<Draft>(),[profile,setProfile]=useState<Profile>(emptyProfile),[sections,setSections]=useState<Section[]>([]);
  const [choices,setChoices]=useState<Record<string,string>>({}),[dirty,setDirty]=useState(false);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const [preview,setPreview]=useState<{hash:string;payload:unknown}>(),[consent,setConsent]=useState(false),[partial,setPartial]=useState(false);
  const [activeStep,setActiveStep]=useState<BuilderStep>(1);
  const [previewOpen,setPreviewOpen]=useState(true);
  const alive=useRef(true),pending=useRef<{key:string;id:string}|undefined>(undefined);
  const initializedDraft=useRef<string | undefined>(undefined);
  // A new CV includes repo projects by default. Keep an explicit opt-out in
  // memory so changing evidence selections does not silently re-add a project
  // that the user intentionally removed during the same draft session.
  const excludedNewCvProjects=useRef<{draftId:string;ids:Set<string>}>({draftId:'',ids:new Set()});
  const saveInFlight=useRef(false);
  const editorEpoch=useRef(0);
  const preparation=useRef(new RepoPreparation((id,repositoryIds,sourceKey)=>call('/github/jobs','POST',{id,...(sourceKey?{cvRevisionId:sourceKey}:{}),repositoryIds},id)));
  const selectionKey=JSON.stringify([...selected].sort((a,b)=>a-b));
  const selectedKeyRef=useRef(selectionKey);selectedKeyRef.current=selectionKey;
  const readTiming=useRef<{id:string;started:number}|undefined>(undefined);
  useEffect(()=>{
    if(draft&&initializedDraft.current!==draft.id){initializedDraft.current=draft.id;setActiveStep(2);}
    if(!draft)setActiveStep(1);
  },[draft?.id]);
  useEffect(()=>{
    if(!active||busy||!options?.connected||!selected.length)return;
    const timer=window.setTimeout(()=>{
      // Deliberately silent: no busy state, notice, selection or history refresh.
      if(document.visibilityState==='visible')void preparation.current.start(JSON.parse(selectionKey) as number[],cv).catch(()=>{});
    },3000);
    return()=>window.clearTimeout(timer);
  },[selectionKey,cv,active,busy,options?.connected]);
  function finishReadTiming(id:string){
    if(readTiming.current?.id!==id)return;
    performance.measure('github-click-to-review',{start:readTiming.current.started,end:performance.now()});
    readTiming.current=undefined;
  }
  async function readSelectedRepos(){
    const key=selectionKey,ids=[...selected],started=performance.now();
    let id=await preparation.current.start(ids,cv);
    if(!alive.current||selectedKeyRef.current!==key)return;
    // Preparation already verifies access and pins each repository head. Do
    // not POST the same job again with verifyFresh here: a queued job can be
    // reported as not reusable and incorrectly produce 409 RELINK_REQUIRED.
    let result=record(await call(`/github/jobs/${id}/status`,'GET',undefined,id));
    if(result.stale===true){
      preparation.current.clear();id=await preparation.current.start(ids,cv);
      result=record(await call(`/github/jobs/${id}/status`));
    }
    if(!alive.current||selectedKeyRef.current!==key)return;
    const state=string(result.state);
    setCollectionProgress(repoProgress(result));
    readTiming.current={id,started};
    setOptions(old=>old?({...old,collections:[{id,state,createdAt:new Date().toISOString()},...old.collections.filter(j=>j.id!==id)]}):old);
    setCollection(id);
    if(['REVIEW','COMPLETED'].includes(state)){
      finishReadTiming(id);setNotice('Đã có bằng chứng; bạn có thể tạo hồ sơ.');
    }else setNotice('Đã xếp hàng đọc repo. Giữ trang mở hoặc mở lại từ danh sách lượt.');
  }
  useEffect(()=>{
    if(!collection)return;
    let cancelled=false;
    let timer:number|undefined;
    const poll=async()=>{
      try{
        const result=record(await call(`/github/jobs/${collection}/status`,'GET',undefined,collection));
        if(cancelled)return;
        const state=string(result.state);
        const progress=repoProgress(result);
        setCollectionProgress(progress);
        setOptions(old=>old?({...old,collections:old.collections.map(job=>job.id===collection?{...job,state,createdAt:job.createdAt}:job)}):old);
        if(['REVIEW','COMPLETED','FAILED','STOPPED'].includes(state)&&timer!==undefined)window.clearInterval(timer);
        if(['REVIEW','COMPLETED'].includes(state)&&progress===0){
          setError('Lượt đọc repo không có bằng chứng hoàn tất. Hãy bấm Đọc repo đã chọn để tạo lượt mới.');
        }
      }catch{ /* a later poll or explicit refresh will recover transient failures */ }
    };
    const current=options?.collections.find(job=>job.id===collection);
    if(current&&isActiveJobState(current.state))timer=window.setInterval(()=>void poll(),1200);
    void poll();
    return()=>{cancelled=true;if(timer!==undefined)window.clearInterval(timer);};
  },[collection]);
  useEffect(()=>{
    if(activeStep!==3||!draft||dirty||preview||draft.jobs.some(job=>isActiveJobState(job.state)))return;
    let cancelled=false;
    void call(`/cv-builder/drafts/${draft.id}/preview`,'POST',{expectedVersion:draft.version})
      .then(value=>{
        if(cancelled)return;
        const result=record(value);
        const hash=string(result.hash);
        if(!/^[0-9a-f]{64}$/.test(hash))throw new ApiError('Bản xem trước dữ liệu không hợp lệ.');
        setPreview({hash,payload:result.payload});
      })
      .catch(error=>{
        if(!cancelled&&alive.current)setError(error instanceof Error?error.message:'Không tạo được bản xem trước dữ liệu.');
      });
    return()=>{cancelled=true;};
  },[activeStep,draft?.id,draft?.version,draft?.jobs,dirty,preview]);
  function requestId(key:string){if(pending.current?.key!==key)pending.current={key,id:crypto.randomUUID()};return pending.current.id;}
  async function refresh(){
    const value=await loadOptions();if(!alive.current)return;
    setOptions(old=>({...value,repositories:old?.repositories||value.repositories}));
    if(value.connected)void loadRepositories().then(page=>{if(alive.current)repos.reset(page);}).catch(()=>{});
    cvs.reset({items:value.cvs,nextCursor:value.cvCursor,limited:false});
    if(editorEpoch.current===0&&value.drafts[0]){
      const loaded=await read(value.drafts[0].id,collection);
      if(alive.current&&editorEpoch.current===0)adopt(loaded);
    }
  }
  const wasActive=useRef(active);
  useEffect(()=>{if(active&&wasActive.current===false)void refresh().catch(e=>{if(alive.current)setError(e instanceof Error?e.message:'Không tải được dữ liệu Builder.');});wasActive.current=active;},[active]);
  function adopt(d:Draft){
    editorEpoch.current++;
    if(excludedNewCvProjects.current.draftId!==d.id){
      excludedNewCvProjects.current={draftId:d.id,ids:new Set()};
    }
    setPdfUrl(undefined);if(d.jobs[0]?.state==='FAILED')pending.current=undefined;
    const selected=Object.fromEntries(d.selections.map(c=>[c.id,c.role]));
    const content=d.sections.map(s=>s.content.toLowerCase()).join(' ');
    const missing=d.comparison.filter(f=>['mine','partial'].includes(selected[f.id])&&['technology','implementation','contribution'].includes(f.level)&&!content.includes(f.skill.toLowerCase()));
    const restored=missing.length&&!d.approved_revision&&!d.jobs.some(j=>['QUEUED','RUNNING'].includes(j.state));
    const migratedProfile=mergeRepoSkills(d.profile,d.comparison,selected);
    const originalSections=d.sections;
    const normalizedSections=splitLegacySections(migratedProfile,originalSections);
    const legacySectionsChanged=JSON.stringify(normalizedSections)!==JSON.stringify(originalSections);
    if(legacySectionsChanged)d={...d,sections:normalizedSections};
    const skillsChanged=JSON.stringify(migratedProfile.skills)!==JSON.stringify(d.profile.skills);
    setDraft(d);setProfile(migratedProfile);setChoices(selected);
    const hasGeneratedDraft=Boolean(d.projectSources.length)||d.comparison.some(f=>f.coverage==='not_applicable')||d.jobs.some(job=>job.kind==='generate'&&job.state==='COMPLETED')||d.sections.some(section=>section.id.startsWith('repo-project-'));
    const repoCandidates=hasGeneratedDraft?repoProjectSections(d.comparison,selected,d.profile.language,d.sections,d.projectSources,d.repoEvidence):[];
    const savedRepoIds=new Set(d.sections.filter(section=>section.id.startsWith('repo-project-')).map(section=>section.id));
    // A new CV starts with repo summaries selected. An existing CV keeps its
    // projects as the source of truth and shows repo summaries as opt-in.
    // After the first save, the presence of a repo section preserves the
    // user's choice instead of re-adding an item that was intentionally removed.
    const seedNewCv=!d.hasCv&&d.version===1&&!savedRepoIds.size;
    const repoProjects=repoCandidates.filter(section=>savedRepoIds.has(section.id)||
      (seedNewCv&&!excludedNewCvProjects.current.ids.has(section.id)));
    const repoProjectsChanged=JSON.stringify(d.sections.filter(section=>section.id.startsWith('repo-project-')))!==JSON.stringify(repoProjects)||d.sections.some(isRepoUses);
    const baseSections=restored?[...d.sections,{id:'restored-github-selection',title:d.profile.language==='en'?'Project skills':'Kỹ năng từ dự án',content:[...new Set(missing.map(f=>f.skill))].join(', '),citations:missing.map(f=>'github:'+f.id)}]:d.sections;
    // Generated technology bullets are merged into their project section, never shown on their own.
    const sectionsWithProjects=baseSections.filter(s=>!s.id.startsWith('repo-project-')&&!isRepoUses(s));
    setSections(repoProjects.length?[...sectionsWithProjects,...repoProjects]:sectionsWithProjects);
    setDirty(Boolean(d.profile_hydrated||legacySectionsChanged||restored||skillsChanged||repoProjectsChanged));
    if(restored||d.id!==draft?.id||d.version!==draft?.version){setPreview(undefined);setConsent(false);}
  }
  async function run(task:()=>Promise<void>){setBusy(true);setError('');setNotice('');try{await task();}catch(e){if(alive.current)setError(e instanceof Error?e.message:'Chưa hoàn tất yêu cầu.');}finally{if(alive.current)setBusy(false);}}
  async function saveCurrentDraft(){
    if(!draft||saveInFlight.current)return;
    saveInFlight.current=true;
    // Section content is edited directly in textareas. An intentionally
    // cleared block is a removed block; sending it to the API violates the
    // Section contract (title/content/citations are non-empty) and produces
    // an opaque 422 during an otherwise valid merge/save.
    const confirmedGithub=new Set(Object.entries(choices)
      .filter(([,role])=>role==='mine'||role==='partial')
      .map(([id])=>`github:${id}`));
    const persistedSections=sections
      .map(section=>({...section,citations:section.citations.filter(citation=>
        !citation.startsWith('github:')||confirmedGithub.has(citation))}))
      .filter(section=>section.title.trim()&&section.content.trim()&&section.citations.length);
    if(persistedSections.length!==sections.length)setSections(persistedSections);
    const snapshot={
      draftId:draft.id,
      expectedVersion:draft.version,
      profile,
      selections:Object.entries(choices).map(([id,role])=>({id,role})),
      sections:persistedSections,
    };
    const payload={profile:snapshot.profile,selections:snapshot.selections,sections:snapshot.sections};
    const updateSavedDraft=(saved:Draft)=>{
      adopt(saved);
      setOptions(old=>old?({...old,drafts:old.drafts.map(item=>item.id===saved.id?{...item,name:saved.profile.name,targetRole:saved.profile.targetRole}:item)}):old);
    };
    try{
      const body={expectedVersion:snapshot.expectedVersion,...payload};
      await call(`/cv-builder/drafts/${snapshot.draftId}`,'PUT',{...body,requestId:requestId(JSON.stringify(body))},collection);
      updateSavedDraft(await read(snapshot.draftId,collection));
      setNotice('Đã lưu CV và thiết kế. Kiểm tra bản đã lưu, xác nhận rồi duyệt CV hiện tại.');
    }catch(error){
      if(!(error instanceof ApiError)||error.status!==409)throw error;
      // A 409 can mean either a stale version or a changed GitHub/CV source.
      // Read the current draft only to distinguish those cases; never replace
      // the user's in-progress profile with the remote version automatically.
      let latest:Draft;
      try{latest=await read(snapshot.draftId,collection);}catch{throw error;}
      const latestPayload={profile:latest.profile,selections:latest.selections,sections:latest.sections};
      if(latest.version>snapshot.expectedVersion&&JSON.stringify(latestPayload)===JSON.stringify(payload)){
        // The original request was committed but its response was lost, or a
        // duplicate request raced it. Treat it as success, not as data loss.
        updateSavedDraft(latest);
        setNotice('CV đã được lưu trước đó. Bản mới nhất đã được đồng bộ.');
        return;
      }
      if(latest.version>snapshot.expectedVersion){
        // Keep local edits visible. The next explicit save will use the latest
        // version after the user has reviewed the conflict.
        setDraft(latest);
        setPreview(undefined);setConsent(false);setDirty(true);
        throw new Error('CV đã được thay đổi ở nơi khác. Nội dung bạn đang chỉnh sửa vẫn được giữ lại; hãy kiểm tra rồi bấm Lưu lại.');
      }
      throw error;
    }finally{saveInFlight.current=false;}
  }
  async function saveAndExportPdf(){
    if(!draft||!profileComplete||!sections.length)return;
    if(dirty)await saveCurrentDraft();
    let current=await read(draft.id,collection);
    if(!current.approved_revision){
      await call(`/cv-builder/drafts/${current.id}/approve`,'POST',{expectedVersion:current.version},collection);
      current=await read(current.id,collection);
    }
    await call(`/cv-builder/drafts/${current.id}/export`,'POST',{requestId:requestId(`export:${current.id}:${current.version}`),expectedVersion:current.version},collection);
    adopt(await read(current.id,collection));
  }
  function showMoreRepos(){repos.revealNext();}
  function showMoreCvs(){cvs.revealNext();}
  useEffect(()=>{alive.current=true;void run(async()=>{
    // Returning from GitHub OAuth: finish the link here, then load repos as usual.
    if(githubCallback&&!callbackStarted.current){
      callbackStarted.current=true;
      try{await completeGithubLink(githubCallback);if(alive.current)setNotice('Đã liên kết GitHub. Chọn repo để thu thập bằng chứng.');}
      catch(e){if(alive.current)setError(e instanceof Error?e.message:'Không hoàn tất liên kết GitHub. Hãy thử liên kết lại.');}
      finally{onGithubCallbackDone?.();}
    }
    await refresh();
  });return()=>{alive.current=false;};},[]);
  function resetEditor(){
    editorEpoch.current=0;setDraft(undefined);setSections([]);setProfile(emptyProfile);setChoices({});setDirty(false);
    setCollection('');setSelected([]);setSelectedCollections([]);setPdfUrl(undefined);setPreview(undefined);setActiveStep(1);
  }
  const latestJobs=draft?.jobs.filter((j,i,all)=>all.findIndex(other=>other.kind===j.kind)===i)||[];
  const evidenceGroups=draft?groupEvidence(draft.comparison):[];
  const allCollectionsSelected=Boolean(options?.collections.length)&&selectedCollections.length===options?.collections.length;
  const working=draft?.jobs.some(j=>isActiveJobState(j.state));
  const collectionState=options?.collections.find(job=>job.id===collection)?.state;
  const collectionReady=(collectionState==='REVIEW'||collectionState==='COMPLETED')&&collectionProgress!==null&&collectionProgress>0;
  const githubReading=Boolean(collectionState&&isActiveJobState(collectionState));
  const missingProfileFields=[!profile.name.trim()?'Họ tên':'',!profile.targetRole.trim()?'Vị trí ứng tuyển':''].filter(Boolean);
  const profileComplete=missingProfileFields.length===0;
  useEffect(()=>{
    if(!draft||!working||dirty)return;
    let cancelled=false,inFlight=false;
    const id=draft.id,activeIds=draft.jobs.filter(j=>isActiveJobState(j.state)).map(j=>j.id);
    const timer=window.setInterval(()=>{
      if(inFlight)return;inFlight=true;
      const workflowId=collection||draft.id;
      void Promise.all(activeIds.map(id=>getJobStatus(id,workflowId))).then(async statuses=>{
        if(!alive.current||cancelled)return;
        const byId=new Map(statuses.map(status=>[status.id,status]));
        if(statuses.length&&statuses.every(status=>!isActiveJobState(status.state))){
          // Keep polling active until the new content/version is adopted together.
          // Publishing terminal statuses first cleans up this effect and cancels
          // the read below, leaving approval bound to the pre-generation version.
          const current=await read(id,workflowId);
          if(alive.current&&!cancelled){clearInterval(timer);adopt(current);}
        }else{
          setDraft(current=>current?.id===id?{...current,jobs:current.jobs.map(job=>byId.get(job.id)??job)}:current);
        }
      }).catch(e=>{
        if(!alive.current||cancelled)return;
        if(e instanceof ApiError&&e.status===404){
          clearInterval(timer);
          setDraft(current=>current?.id===id?{...current,jobs:current.jobs.map(job=>isActiveJobState(job.state)?{...job,state:'FAILED',error_code:'JOB_NOT_FOUND'}:job)}:current);
          setError('Lượt xuất PDF không còn tồn tại. Vui lòng bấm tạo PDF lại.');
          return;
        }
        setError(e instanceof Error?e.message:'Mất kết nối.');
      }).finally(()=>{inFlight=false;});
    },1500);
    return()=>{cancelled=true;clearInterval(timer);};
  },[draft?.id,working,dirty]);
  useEffect(()=>{
    if(!collection)return;
    let inFlight=false,cancelled=false;
    const timer=window.setInterval(()=>{if(inFlight)return;inFlight=true;
      void call(`/github/jobs/${collection}/status`).then(value=>{if(cancelled||!alive.current)return;const r=record(value);if(['REVIEW','COMPLETED','FAILED','STOPPED'].includes(string(r.state))){
        clearInterval(timer);setOptions(old=>old?({...old,collections:old.collections.map(j=>j.id===collection?{...j,state:string(r.state)}:j)}):old);
        if(['FAILED','STOPPED'].includes(string(r.state))){preparation.current.clear();setError('Lượt đọc repo chưa hoàn tất. Bạn có thể bấm đọc lại.');return;}
        finishReadTiming(collection);
        setNotice('\u0110\u00e3 c\u00f3 b\u1eb1ng ch\u1ee9ng; b\u1ea1n c\u00f3 th\u1ec3 t\u1ea1o h\u1ed3 s\u01a1.');
      }}).catch(e=>{if(!cancelled&&alive.current)setError(e instanceof Error?e.message:'Unable to read GitHub job status.');}).finally(()=>{inFlight=false;});
    },1500);
    return()=>{cancelled=true;clearInterval(timer);};
  },[collection]);
  function selectSkills(next:Record<string,string>){
    setChoices(next);
    if(draft)setProfile(previous=>mergeRepoSkills(previous,draft.comparison,next));
    const eligible=draft?.comparison.filter(f=>['mine','partial'].includes(next[f.id])&&['technology','implementation','contribution'].includes(f.level))||[];
    setSections(previous=>{
      const rest=previous.filter(s=>!['confirmed-github-selection','restored-github-selection'].includes(s.id)&&!s.id.startsWith('repo-project-')&&!isRepoUses(s));
      const previousRepoIds=new Set(previous.filter(section=>section.id.startsWith('repo-project-')).map(section=>section.id));
      const generated=Boolean(draft?.projectSources.length)||draft?.comparison.some(f=>f.coverage==='not_applicable')||draft?.jobs.some(job=>job.kind==='generate'&&job.state==='COMPLETED')||previousRepoIds.size>0;
      const candidates=draft&&generated?repoProjectSections(draft.comparison,next,profile.language,previous,draft.projectSources,draft.repoEvidence):[];
      const projects=candidates.filter(section=>previousRepoIds.has(section.id)||
        Boolean(draft&&!draft.hasCv&&!excludedNewCvProjects.current.ids.has(section.id)));
      return [...rest,...(eligible.length?[{id:'confirmed-github-selection',title:profile.language==='en'?'Project skills':'Kỹ năng từ dự án',content:[...new Set(eligible.map(f=>f.skill))].join(', '),citations:eligible.map(f=>'github:'+f.id)}]:[]),...projects];
    });
    changed();
  }
  function changeLanguage(language:Profile['language']){
    setProfile(previous=>({...previous,language}));
    setSections(previous=>{
      const base=previous.filter(section=>!section.id.startsWith('repo-project-')&&!isRepoUses(section))
        .map(section=>localizedSection(section,language));
      const previousRepoIds=new Set(previous.filter(section=>section.id.startsWith('repo-project-')).map(section=>section.id));
      const candidates=draft?repoProjectSections(draft.comparison,choices,language,previous,draft.projectSources,draft.repoEvidence):[];
      const projects=candidates.filter(section=>previousRepoIds.has(section.id));
      return [...base,...projects];
    });
    changed();
  }
  function editSkillCategory(category:SkillEntry['category'],value:string){
    const names=[...new Set(value.split(/[\n,;]/).map(name=>name.trim()).filter(Boolean))];
    setProfile(previous=>({...previous,skills:[...previous.skills.filter(skill=>skill.category!==category||skill.source!=='user'),...names.map(name=>({name,category,source:'user' as const}))]}));changed();
  }
  function changed(){editorEpoch.current++;setPdfUrl(undefined);setDirty(true);setPreview(undefined);setConsent(false);}
  function addCustomSection(){
    if(sections.length>=30)return;
    setSections(old=>[...old,{id:`user-custom-${crypto.randomUUID()}`,title:'Mục tự khai mới',content:'',citations:['user:custom']}]);
    changed();
  }
  async function deleteGithubJobs(ids?:string[]){
    const prompt=ids
      ?`Xóa vĩnh viễn ${ids.length} lượt GitHub đã chọn? Hồ sơ CV và chat dùng các lượt này cũng sẽ bị xóa.`
      :'Xóa tất cả lượt GitHub đã lưu, kể cả lượt không hiển thị trong danh sách? Hồ sơ CV và chat liên quan cũng sẽ bị xóa.';
    if(!window.confirm(prompt))return;
    preparation.current.clear();setSelected([]);readTiming.current=undefined;
    await preparation.current.settle();
    const result=record(await call('/cv-builder/github-jobs','DELETE',ids?{ids}:undefined));
    if(typeof result.deleted!=='number')throw new Error('Ph\u1ea3n h\u1ed3i x\u00f3a GitHub kh\u00f4ng h\u1ee3p l\u1ec7.');
    const deletedIds=new Set(ids||options?.collections.map(job=>job.id)||[]);
    if(!ids||deletedIds.has(collection))setCollection('');
    if(!ids||(draft&&deletedIds.has(draft.github_job_id))){setDraft(undefined);setPdfUrl(undefined);}
    setSelectedCollections([]);
    await refresh();
    setNotice(`\u0110\u00e3 x\u00f3a ${result.deleted} l\u01b0\u1ee3t GitHub v\u00e0 d\u1eef li\u1ec7u li\u00ean quan kh\u1ecfi c\u01a1 s\u1edf d\u1eef li\u1ec7u.`);
  }
  const stepCopy:Record<BuilderStep,{eyebrow:string;title:string;description:string}>={
    1:{eyebrow:'01 / NGUỒN ĐẦU VÀO',title:'Repo và CV đầu vào',description:'Chọn nguồn GitHub và CV gốc để tạo một hồ sơ mới có dẫn chứng.'},
    2:{eyebrow:'02 / XÁC NHẬN',title:'Xác nhận bằng chứng và thông tin',description:'Chọn đúng kỹ năng, vai trò và thông tin bạn muốn đưa vào hồ sơ.'},
    3:{eyebrow:'03 / XUẤT HỒ SƠ',title:'Thiết kế hồ sơ và tạo PDF',description:'Hoàn thiện bố cục, xem trước và xuất bản PDF đã được duyệt.'},
  };
  const legacyProfileLabel=draft?.hasCv?'Đã điền từ CV cũ · có thể bổ sung':'Chưa có CV cũ · nhập mới hoặc bổ sung từ repo';
  const repoProfileLabel=draft?.comparison.length?'Có dữ liệu mới từ repo · có thể bổ sung':'Chưa có dữ liệu repo cho nhóm này';
  const repoProjectCandidates=draft?repoProjectSections(draft.comparison,choices,profile.language,sections,draft.projectSources,draft.repoEvidence):[];
  const renderSectionEditor=(kind:'projects'|'skills')=>{
    const visible=sections.filter(section=>kind==='projects'?isCvProjectSection(section):(section.id==='profile-skills'||section.id==='confirmed-github-selection'||section.id==='restored-github-selection'));
    return <section className="cv-section-editor cv-section-editor--inline" aria-labelledby={`cv-section-editor-${kind}`}>
      <div className="cv-section-editor-heading"><div><span className="cv-section-kicker">NỘI DUNG ĐƯỢC CHỌN</span><h3 id={`cv-section-editor-${kind}`}>{kind==='projects'?'Dự án nổi bật trong CV cũ':'Kỹ năng đã xác nhận'}</h3><p>Kiểm tra và bổ sung nội dung trước khi lưu thông tin.</p></div><span className="cv-section-editor-count">{visible.length} mục</span></div>
      <div className="cv-section-editor-grid cv-section-editor-grid--single">
        <section className="cv-section-editor-group" aria-label={kind==='projects'?'Các dự án trong CV cũ':'Các kỹ năng đã xác nhận'}>
          {visible.map(section=><article className="cv-section-editor-item" key={section.id}>
            <label>Tên mục<input value={section.title} maxLength={150} onChange={e=>{setSections(old=>old.map(item=>item.id===section.id?{...item,title:e.target.value}:item));changed();}}/></label>
            <label>Nội dung<textarea rows={kind==='projects'?7:4} maxLength={10000} value={section.content} onChange={e=>{setSections(old=>old.map(item=>item.id===section.id?{...item,content:e.target.value}:item));changed();}}/></label>
            <small>Nguồn: {section.citations.join(', ')}</small>
            {section.id.startsWith('repo-project-')&&(draft?.projectSources||[]).filter(source=>section.id===`repo-project-${source.repositoryId}`).map(source=><p key={source.repositoryId}><a href={source.url} target="_blank" rel="noreferrer">Mở {source.name} tại README đã đọc ({source.sha.slice(0,7)})</a></p>)}
            <button className="link-button" type="button" onClick={()=>{setSections(old=>old.filter(item=>item.id!==section.id));changed();}}>Bỏ mục này</button>
          </article>)}
          {!visible.length&&<p className="cv-section-editor-empty">Chưa có dữ liệu nhóm này. Hãy xác nhận kỹ năng hoặc bổ sung nội dung ở phía trên.</p>}
        </section>
      </div>
    </section>;
  };
  const renderRepoProjectReview=()=>{
    const includedIds=new Set(sections.filter(section=>section.id.startsWith('repo-project-')).map(section=>section.id));
    const toggleProject=(candidate:Section,included:boolean)=>{
      if(!draft?.hasCv){
        if(included)excludedNewCvProjects.current.ids.delete(candidate.id);
        else excludedNewCvProjects.current.ids.add(candidate.id);
      }
      setSections(previous=>{
        const without=previous.filter(section=>section.id!==candidate.id);
        return included?[...without,candidate]:without;
      });
      changed();
    };
    return <section className="cv-repo-project-review" aria-labelledby="cv-repo-project-review-title">
      <div className="cv-repo-project-review-heading">
        <div><span className="cv-section-kicker">TÓM TẮT TỪ REPO VỪA ĐỌC</span><h3 id="cv-repo-project-review-title">Dự án nổi bật từ repo</h3><p>{draft?.hasCv?'Các dự án trong CV cũ được giữ nguyên. Phần repo mới chỉ để tham khảo và không được lưu mặc định.':'Các dự án đọc được từ repo đã được chọn sẵn để đưa vào CV mới. Bạn có thể bỏ chọn mục không muốn sử dụng trước khi lưu.'}</p></div>
        <span className="cv-section-editor-count">{repoProjectCandidates.length} repo</span>
      </div>
      <div className="cv-repo-project-review-list">
        {repoProjectCandidates.map(candidate=>{
          const included=includedIds.has(candidate.id);
          const current=sections.find(section=>section.id===candidate.id)||candidate;
          const projectName=current.content.split('\n')[0]||'Dự án từ repo';
          const source=(draft?.projectSources||[]).find(item=>candidate.id===`repo-project-${item.repositoryId}`);
          return <article className={`cv-repo-project-item${included?' is-included':''}`} key={candidate.id}>
            <div className="cv-repo-project-item-heading">
              <label className="cv-repo-project-choice"><input type="checkbox" checked={included} onChange={event=>toggleProject(candidate,event.target.checked)} /><span><strong>{projectName}</strong><small>{included?'Sẽ được lưu vào dữ liệu CV':'Chỉ hiển thị để tham khảo'}</small></span></label>
              <span className="cv-repo-project-badge">{included?'Đã chọn':'Không lưu'}</span>
            </div>
            <label className="cv-repo-project-content">Mô tả dự án<textarea rows={6} value={current.content} readOnly={!included} onChange={event=>{if(!included)return;setSections(old=>old.map(section=>section.id===candidate.id?{...section,content:event.target.value}:section));changed();}} /></label>
            {source&&<p className="cv-repo-project-source"><a href={source.url} target="_blank" rel="noreferrer">Mở {source.name} tại README đã đọc ({source.sha.slice(0,7)})</a></p>}
            {(()=>{
              const evidence=draft?.repoEvidence?.find(item=>`repo-project-${item.repositoryId}`===candidate.id);
              if(!evidence||(!evidence.resources.length&&!evidence.applications.length&&!evidence.usages.length))return null;
              const links=(items:{evidence:{path:string;route?:string;detail?:string;url:string}[]}['evidence'])=>items.map(link=>
                <a key={link.url+(link.route||'')+(link.detail||'')} href={link.url} target="_blank" rel="noreferrer">{link.route?`${link.route} · `:link.detail?`${link.detail} · `:''}{link.path}</a>);
              return <details className="cv-repo-project-evidence">
                <summary>Bằng chứng trong repo tại commit {evidence.sha.slice(0,7)}</summary>
                <p>Mỗi chức năng và công nghệ trong mô tả đều lấy từ các tệp dưới đây. Không có mục nào được suy đoán ngoài repo.</p>
                {evidence.resources.length>0&&<><h4>Chức năng (route / controller)</h4><ul>{evidence.resources.map(item=><li key={item.name}><strong>{resourceLabel(item.name,'vi')}</strong>{links(item.evidence)}</li>)}</ul></>}
                {evidence.applications.map(application=><Fragment key={application.skill}><h4>{applicationSkillName(application.skill)}: {applicationRoleLabel(application.role)}</h4>
                  <ul>{application.areas.map(item=><li key={item.name}><strong>{resourceLabel(item.name,'vi')}</strong>{links(item.evidence)}</li>)}</ul></Fragment>)}
                {evidence.usages.length>0&&<><h4>Công nghệ được dùng ở đâu</h4><ul>{evidence.usages.map(item=><li key={item.skill}><strong>{item.skill}</strong>{links(item.evidence)}</li>)}</ul></>}
              </details>;
            })()}
          </article>;
        })}
        {!repoProjectCandidates.length&&<p className="cv-section-editor-empty">Chưa có tóm tắt dự án từ repo. Hãy chọn kỹ năng hoặc bằng chứng triển khai ở phía trên để tạo mô tả có căn cứ.</p>}
      </div>
    </section>;
  };
  const showPreviewButton=previewOpen?null:<div className="cv-split-reveal"><button className="button secondary" type="button" onClick={()=>setPreviewOpen(true)}><Eye size={17} aria-hidden="true"/> Hiện xem trước CV</button></div>;
  const livePreview=(note:string)=>previewOpen&&draft?<aside className="cv-split-preview" aria-label="Xem trước CV">
    <CvLivePreview draftId={draft.id} version={draft.version} profile={profile} sections={sections} selections={Object.entries(choices).map(([id,role])=>({id,role}))} workflowId={collection||draft.id} note={note} onHide={()=>setPreviewOpen(false)}/>
  </aside>:null;
  return <section className={`cv-builder github-panel ${activeStep===1?'cv-builder-source-step':activeStep===2?'cv-builder-evidence-step':activeStep===3?'cv-builder-design-step':''}`}>
    <div className="page-heading"><div><span className="eyebrow">{stepCopy[activeStep].eyebrow}</span><h1>{stepCopy[activeStep].title}</h1><p>{stepCopy[activeStep].description}</p></div></div>
    <nav className="cv-builder-progress" role="tablist" aria-label="Các bước tạo hồ sơ">
      {(['Repo và CV đầu vào','Xác nhận bằng chứng','Duyệt và xuất PDF'] as const).map((label,index)=>{
        const step=(index+1) as BuilderStep;
        const available=step===1 || (step===2&&Boolean(draft)) || (step===3&&Boolean(draft&&profileComplete));
        return <button key={label} role="tab" aria-selected={activeStep===step} type="button" className={activeStep===step?'active':''} disabled={!available} onClick={()=>setActiveStep(step)}><span>{step}</span><strong>{label}</strong></button>;
      })}
    </nav>
    {(error||notice||busy)&&<div className="cv-builder-feedback">
      {error&&<p role="alert" className="match-error">{error} <button className="link-button" disabled={busy} onClick={()=>void run(refresh)}>Tải lại</button></p>}
      {(notice||busy)&&<p role="status">{busy?'Đang lưu hoặc kiểm tra dữ liệu…':notice}</p>}
    </div>}
    {activeStep===1&&<>
    <div className="panel github-form cv-input-source">
      <div className="cv-source-panel-heading"><div><span className="cv-section-kicker">BƯỚC 01 · NGUỒN ĐẦU VÀO</span><h2>Repo và CV đầu vào</h2><p>Chọn dữ liệu có thật để hồ sơ mới giữ được dấu vết và ngữ cảnh.</p></div><span className="cv-source-count">{selected.length}<small>/3 repo</small></span></div>
      {!options&&<p>Đang tải hồ sơ…</p>}
      {options&&!options.connected&&<aside className="cv-github-connect-card" aria-labelledby="cv-github-connect-title">
        <div className="cv-github-connect-mark" aria-hidden="true"><Github size={22}/></div>
        <div className="cv-github-connect-copy"><span className="cv-section-kicker">NGUỒN DẪN CHỨNG</span><h3 id="cv-github-connect-title">Liên kết GitHub để chọn repo</h3><p>{options.configured?'Cấp quyền đọc repo bạn chọn để CV có dẫn chứng rõ ràng từ dự án thật.':'Máy chủ chưa cấu hình GitHub App. Hãy liên hệ quản trị viên để bật chức năng liên kết.'}</p></div>
        <button className="button primary cv-github-connect-button" type="button" disabled={!options.configured} onClick={options.configured?()=>void run(startGithubLink):undefined}>{options.configured?'Cấp quyền liên kết GitHub':'GitHub chưa sẵn sàng'} <ArrowUpRight size={17}/></button>
      </aside>}
      {options?.connected&&<div className="cv-github-connection" role="group" aria-label="Kết nối GitHub">
        <span><Github size={16} aria-hidden="true"/> Đã liên kết {options.login||'GitHub'} · token tối đa 8 giờ, hết hạn cần liên kết lại</span>
        <div>
          {options.installationUrl&&<a className="button plain" href={options.installationUrl} target="_blank" rel="noreferrer">Cấp quyền thêm repo</a>}
          <button className="button plain" type="button" disabled={busy} onClick={()=>void run(startGithubLink)}>Liên kết lại</button>
          <button className="button plain" type="button" disabled={busy} onClick={()=>void run(async()=>{await disconnectGithub(false);await refresh();})}>Ngắt liên kết, giữ lịch sử</button>
          <button className="button plain" type="button" disabled={busy} onClick={()=>setPurging(true)}>Ngắt và xóa dữ liệu GitHub</button>
        </div>
        {purging&&<div className="cv-github-purge" role="alertdialog" aria-labelledby="cv-github-purge-title">
          <p id="cv-github-purge-title"><strong>Xóa toàn bộ dữ liệu GitHub?</strong> Mọi lượt thu thập repo cùng CV và cuộc chat tạo từ chúng sẽ bị xóa vĩnh viễn.</p>
          <button className="button primary" type="button" disabled={busy} onClick={()=>void run(async()=>{await disconnectGithub(true);setPurging(false);resetEditor();await refresh();if(alive.current)setNotice('Đã ngắt liên kết và xóa dữ liệu GitHub.');})}>Xóa vĩnh viễn</button>
          <button className="button secondary" type="button" disabled={busy} onClick={()=>setPurging(false)}>Hủy</button>
        </div>}
      </div>}
      <fieldset className="cv-repo-picker" disabled={busy||!options?.connected}><legend><span>Chọn tối đa 3 repo để thu thập</span><small>{selected.length}/3 đã chọn</small></legend>{repos.items.map(r=><label className="github-check" key={r.id}><input type="checkbox" checked={selected.includes(r.id)} disabled={!selected.includes(r.id)&&selected.length>=3} onChange={e=>setSelected(old=>e.target.checked?[...old,r.id]:old.filter(id=>id!==r.id))}/><span>{r.name}</span></label>)}</fieldset>
      <div className="cv-source-actions">
        {repos.moreAvailable&&<button className="button secondary" disabled={busy||repos.loading&&!repos.readyCount} onClick={showMoreRepos}>{repos.readyCount?'Xem thêm 5 repo':repos.loading?'Đang tải repo…':'Tải thêm 5 repo từ GitHub'}</button>}
        {repos.error&&<button className="button secondary" onClick={repos.retry}>Thử tải tiếp danh sách repo</button>}
      </div>
      {repos.limited&&<p className="caption">Danh sách repo bị giới hạn bởi quyền truy cập hoặc API.</p>}
      <button className="button secondary cv-read-button" aria-busy={githubReading} disabled={busy||githubReading||!selected.length||!options?.connected} onClick={()=>void run(readSelectedRepos)}>{githubReading&&<LoaderCircle className="parser-spinner" size={16}/>} {githubReading?'Đang đọc GitHub…':'Đọc repo đã chọn'}</button>
      <label className="cv-source-field">Lượt GitHub<select value={collection} onChange={e=>setCollection(e.target.value)} disabled={busy}><option value="">Chọn lượt thu thập</option>{options?.collections.map(j=><option key={j.id} value={j.id}>{j.id.slice(0,8)} · {jobStateLabel(j.state)}</option>)}</select></label>
      {githubReading&&<div className="cv-reading-status" role="status" aria-live="polite"><LoaderCircle className="parser-spinner" size={17}/> <span>GitHub đang được đọc. Nút tạo hồ sơ sẽ mở khi bằng chứng sẵn sàng.</span>{collectionProgress!==null&&<div className="github-progress" role="progressbar" aria-label="Tiến độ đọc repo GitHub" aria-valuemin={0} aria-valuemax={100} aria-valuenow={collectionProgress}><span style={{width:`${collectionProgress}%`}} /><strong>{collectionProgress}% repo đã đọc</strong></div>}</div>}
      {Boolean(options?.collections.length)&&<section className="cv-collections" aria-label="Lượt GitHub đã lưu"><div className="cv-collections-heading"><h3>Lượt GitHub đã lưu</h3><label className="cv-select-all"><input type="checkbox" checked={allCollectionsSelected} onChange={event=>setSelectedCollections(event.target.checked?options?.collections.map(job=>job.id)||[]:[])}/>Chọn tất cả ({options?.collections.length})</label></div>
        {options?.collections.map(job=><div className="cv-collection-row" key={job.id}>
          <label><input type="checkbox" checked={selectedCollections.includes(job.id)} onChange={event=>setSelectedCollections(old=>event.target.checked?[...old,job.id]:old.filter(id=>id!==job.id))}/><span className="cv-collection-id">{job.id.slice(0,8)}</span><span className="cv-collection-state">{jobStateLabel(job.state)}</span><time className="cv-collection-time" dateTime={job.createdAt}>{formatDateTime(job.createdAt)}</time></label>
          <button className="link-button" disabled={busy} onClick={()=>setCollection(job.id)}>Mở lượt</button>
        </div>)}
        <div className="cv-collection-actions"><button className="button secondary" disabled={busy||!selectedCollections.length} onClick={()=>void run(()=>deleteGithubJobs(selectedCollections))}>Xóa đã chọn ({selectedCollections.length})</button><button className="button danger" disabled={busy} onClick={()=>void run(()=>deleteGithubJobs())}>Xóa tất cả lượt đã lưu</button></div>
      </section>}
      <label className="cv-source-field">CV gốc<select value={cv} onChange={e=>setCv(e.target.value)} disabled={busy}><option value="">Tôi chưa có CV — tạo mới</option>{cvs.items.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      {cvs.moreAvailable&&<button className="button secondary" disabled={busy||cvs.readyCount===0} onClick={showMoreCvs}>{cvs.readyCount?'Xem thêm 20 CV':'Đang tải CV…'}</button>}
      {cvs.error&&<button className="button secondary" onClick={cvs.retry}>Thử tải tiếp danh sách CV</button>}
      {cv&&<p className="caption">CV cũ chỉ làm nguồn nội dung; hồ sơ mới sẽ theo mẫu infographic và không ghi đè bản gốc.</p>}
      <div className="cv-source-footer"><span>Đã sẵn sàng? Tạo bản nháp mới từ nguồn đã chọn.</span><button className="button primary" disabled={busy||!options?.connected||!collectionReady} onClick={()=>void run(async()=>{const id=crypto.randomUUID();await call('/cv-builder/drafts','POST',{id,githubJobId:collection,...(cv?{cvRevisionId:cv}:{})},collection);const loaded=await read(id,collection);adopt(loaded);setOptions(old=>old?({...old,drafts:[{id:loaded.id,name:loaded.profile.name||'CV chưa đặt tên',targetRole:loaded.profile.targetRole,createdAt:loaded.createdAt||new Date().toISOString()},...old.drafts.filter(d=>d.id!==loaded.id)]}):old);})}>Tạo hồ sơ từ bằng chứng</button></div>
    </div>
    <div className="panel cv-saved-list"><div className="cv-saved-heading"><div><span className="cv-section-kicker">THƯ VIỆN CÁ NHÂN</span><h2>Hồ sơ đã lưu</h2><p>Mở lại bản nháp để tiếp tục hoàn thiện.</p></div><span className="cv-saved-count">{options?.drafts.length||0}</span></div><div className="cv-saved-items">{options?.drafts.map(d=><article className="github-toolbar cv-saved-row" key={d.id}>
      <button className="button secondary" disabled={busy} onClick={()=>void run(async()=>{adopt(await read(d.id));})}><span className="cv-saved-row-title">{d.name||'CV chưa đặt tên'}</span><small>{d.targetRole||'Chưa có vị trí mục tiêu'} · {d.id.slice(0,8)}</small><time className="cv-saved-time" dateTime={d.createdAt}>{formatDateTime(d.createdAt)}</time></button>
      <button className="link-button" disabled={busy} onClick={()=>void run(async()=>{
        if(!window.confirm('Xóa vĩnh viễn hồ sơ này và PDF đã lưu?'))return;
        const result=record(await call(`/cv-builder/drafts/${d.id}`,'DELETE'));
        if(draft?.id===d.id){setDraft(undefined);setPdfUrl(undefined);}
        await refresh();setNotice(result.deletionPending===true?'Đã xóa hồ sơ khỏi danh sách. PDF đang được dọn khỏi storage; bản ghi sẽ bị xóa sau khi hoàn tất.':'Đã xóa hồ sơ và PDF khỏi cơ sở dữ liệu.');
      })}>Xóa hồ sơ</button>
    </article>)}{!options?.drafts.length&&<div className="cv-saved-empty"><strong>Chưa có hồ sơ nào</strong><span>Các bản nháp mới sẽ xuất hiện tại đây.</span></div>}</div></div>
    </>}
    {draft&&<>
      {activeStep===2&&<div className={`cv-split${previewOpen?'':' cv-split--collapsed'}`}><div className="cv-split-main">{showPreviewButton}<fieldset disabled={busy||working} className="panel github-form"><legend>2. Xác nhận bằng chứng và thông tin</legend>
        <section className="cv-evidence-section" aria-labelledby="cv-personal-title">
          <header className="cv-evidence-section-heading"><div><span className="cv-section-kicker">01 · HỒ SƠ</span><h2 id="cv-personal-title">Thông tin cá nhân</h2><p>Thông tin được lấy từ CV cũ nếu có; bạn có thể chỉnh sửa và bổ sung trực tiếp.</p></div><span className="cv-evidence-source">{legacyProfileLabel}</span></header>
          <p className="caption">Thông tin liên hệ đều tùy chọn. Chỉ họ tên và vị trí mục tiêu cần có để biên soạn.</p>
          <div className="cv-evidence-fields">
            <label>Họ tên *<input required value={profile.name} maxLength={150} onChange={e=>{setProfile(p=>({...p,name:e.target.value}));changed();}}/></label>
            <label>Vị trí mục tiêu *<input required value={profile.targetRole} maxLength={150} onChange={e=>{setProfile(p=>({...p,targetRole:e.target.value}));changed();}}/></label>
          </div>
          <div className="cv-contact-grid">{([['phone','Điện thoại','VD: 0901 234 567'],['email','Email','VD: ban@example.com'],['address','Địa chỉ','VD: TP. Hồ Chí Minh'],['github','GitHub','https://github.com/ten-cua-ban'],['linkedin','LinkedIn','https://linkedin.com/in/ten-cua-ban'],['website','Website','https://ten-cua-ban.dev'],['other','Thông tin khác','Thông tin liên hệ bổ sung']] as const).map(([key,label,placeholder])=><label key={key}>{label}<input placeholder={placeholder} value={profile.contact[key]} maxLength={key==='other'?500:300} onChange={e=>{setProfile(p=>({...p,contact:{...p.contact,[key]:e.target.value}}));changed();}}/></label>)}</div>
          <label>Giới thiệu bản thân (tùy chọn)<textarea rows={4} maxLength={3000} value={profile.summary} onChange={e=>{setProfile(p=>({...p,summary:e.target.value}));changed();}}/></label>
          {!profileComplete&&<p role="status">Để biên soạn và xuất PDF, hãy bổ sung: {missingProfileFields.join(', ')}.</p>}
        </section>
        <section className="cv-evidence-section" aria-labelledby="cv-education-title">
          <header className="cv-evidence-section-heading"><div><span className="cv-section-kicker">02 · NĂNG LỰC</span><h2 id="cv-education-title">Học vấn và Kỹ năng</h2><p>Đối chiếu bằng chứng từ repo với nội dung CV cũ, sau đó bổ sung phần còn thiếu.</p></div><span className="cv-evidence-source">{draft.comparison.length?repoProfileLabel:legacyProfileLabel}</span></header>
          {evidenceGroups.map(group=><section className="cv-evidence-group" key={group.id}><header><h3>{group.name}</h3><span title={`Commit ${group.sha}`}>Commit {group.sha.slice(0,7)}</span></header>
            {group.items.map(f=><article className="cv-evidence-item" key={f.id}><div className="cv-evidence-line"><label className="cv-evidence-choice"><input type="checkbox" checked={f.id in choices} onChange={e=>{const next={...choices};if(e.target.checked)next[f.id]='unsure';else delete next[f.id];selectSkills(next);}}/><strong>{f.skill}</strong></label><span className={`cv-evidence-status cv-evidence-status--${coverageClass[f.coverage]||'neutral'}`}>{labels[f.coverage]||'Chưa rõ'}</span></div>
              <div className="cv-evidence-meta"><span>{levels[f.level]||'Kỹ năng'}</span>{f.path&&<span title={f.path}>{fileName(f.path)}</span>}</div>
              {f.id in choices&&<select aria-label={`Vai trò ${f.skill}`} value={choices[f.id]} onChange={e=>selectSkills({...choices,[f.id]:e.target.value})}>{Object.entries(roles).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select>}
            </article>)}
          </section>)}
          {!draft.comparison.length&&<p>Chưa tìm thấy kỹ năng trong phạm vi đã đọc; bạn có thể bổ sung thông tin tự khai.</p>}
          <label>Học vấn (tùy chọn)<textarea rows={5} maxLength={5000} value={profile.education} onChange={e=>{setProfile(p=>({...p,education:e.target.value}));changed();}}/></label>
          <label>Ngoại ngữ (tùy chọn)<textarea rows={3} maxLength={2000} value={profile.languages} onChange={e=>{setProfile(p=>({...p,languages:e.target.value}));changed();}}/></label>
          <h3 className="cv-evidence-subheading">Kỹ năng bổ sung</h3>
          {([['programming_language','Ngôn ngữ lập trình'],['framework_technology','Framework và công nghệ'],['tool_other','Công cụ và khác']] as const).map(([category,label])=><div key={category}><label>{label}<textarea rows={2} placeholder="Ngăn cách bằng dấu phẩy hoặc xuống dòng" value={profile.skills.filter(skill=>skill.category===category&&skill.source==='user').map(skill=>skill.name).join(', ')} onChange={e=>editSkillCategory(category,e.target.value)}/></label><p className="caption">Từ repo đã xác nhận: {profile.skills.filter(skill=>skill.category===category&&skill.source==='github').map(skill=>skill.name).join(', ')||'Chưa có'}</p></div>)}
          {profile.skills.some(skill=>skill.activityMonths)&&<p className="caption">Số tháng hoạt động là ước tính từ các tháng có commit/PR trong phạm vi đã đọc; đây không phải thời gian làm việc hay số năm kinh nghiệm.</p>}
          <p className="caption">Chọn kỹ năng và xác nhận vai trò “Tôi thực hiện” hoặc “Tôi tham gia một phần” để đưa vào CV. Công nghệ chỉ xuất hiện trong repo được ghi nhận là kỹ năng bạn tự xác nhận, không phải bằng chứng đã triển khai.</p>
          {renderSectionEditor('skills')}
        </section>
        <section className="cv-evidence-section" aria-labelledby="cv-project-title">
          <header className="cv-evidence-section-heading"><div><span className="cv-section-kicker">03 · KINH NGHIỆM</span><h2 id="cv-project-title">Dự án và Kinh nghiệm</h2><p>Dữ liệu dự án mới đọc từ repo được đặt cạnh nội dung CV cũ để bạn hoàn thiện lại.</p></div><span className="cv-evidence-source">{draft.projectSources.length?repoProfileLabel:legacyProfileLabel}</span></header>
          <label>Kinh nghiệm làm việc (tùy chọn)<textarea rows={6} maxLength={6000} value={profile.experience} onChange={e=>{setProfile(p=>({...p,experience:e.target.value}));changed();}}/></label>
          <label>Thành tích và hoạt động (tùy chọn)<textarea rows={5} maxLength={5000} value={profile.achievements} onChange={e=>{setProfile(p=>({...p,achievements:e.target.value}));changed();}}/></label>
          {draft.hasCv&&renderSectionEditor('projects')}
          {renderRepoProjectReview()}
          <section className="cv-self-declared" aria-labelledby="cv-self-declared-title">
            <div className="cv-self-declared-heading">
              <div><span className="cv-section-kicker">TÙY CHỌN · BỔ SUNG THÔNG TIN</span><h3 id="cv-self-declared-title">Mục tự khai</h3><p>Thêm một phần riêng cho thông tin bạn muốn đưa vào CV nhưng không đến từ repo hoặc CV gốc.</p></div>
              <button className="button secondary" type="button" disabled={sections.length>=30} onClick={addCustomSection}>+ Thêm mục tự khai</button>
            </div>
            <div className="cv-self-declared-content">
              {sections.filter(isCustomSection).map(section=><article className="cv-self-declared-item" key={section.id}>
                <div className="cv-self-declared-item-heading"><label>Tiêu đề mục<input value={section.title} maxLength={150} onChange={e=>{setSections(old=>old.map(item=>item.id===section.id?{...item,title:e.target.value}:item));changed();}}/></label><button className="link-button" type="button" onClick={()=>{setSections(old=>old.filter(item=>item.id!==section.id));changed();}}>Xóa mục</button></div>
                <label>Nội dung<textarea rows={5} maxLength={10000} placeholder="Ví dụ: hoạt động cộng đồng, chứng chỉ, giải thưởng hoặc định hướng nghề nghiệp…" value={section.content} onChange={e=>{setSections(old=>old.map(item=>item.id===section.id?{...item,content:e.target.value}:item));changed();}}/></label>
                <small>Nguồn: thông tin do bạn cung cấp</small>
              </article>)}
              {!sections.some(isCustomSection)&&<p className="cv-self-declared-empty">Chưa có mục tự khai. Bạn có thể thêm sau khi xác nhận kỹ năng.</p>}
            </div>
          </section>
        </section>
      </fieldset>
      <div className="cv-builder-step-actions">
        <button className="button primary" type="button" disabled={busy||working||!profileComplete} onClick={()=>void run(async()=>{await saveCurrentDraft();setActiveStep(3);})}>Lưu thông tin</button>
      </div></div>{livePreview('Nội dung hiện có, chưa qua Gemini. Ở bước 3, Gemini có thể biên soạn lại câu chữ.')}</div>}
      {activeStep===3&&<>
      <div className={`cv-builder-design-content cv-split${previewOpen?'':' cv-split--collapsed'}`}><div className="cv-split-main">{showPreviewButton}
      <CvAppearance key={draft.id} profile={profile} disabled={busy||Boolean(working)} dirty={dirty} onSave={()=>void run(saveCurrentDraft)} onLanguageChange={changeLanguage} onChange={patch=>{const next={...profile,...patch};if(JSON.stringify(next)!==JSON.stringify(profile)){setProfile(next);changed();}}}/>
      {preview&&!dirty&&<div className="panel github-form"><h2>Duyệt dữ liệu gửi Google Gemini</h2><details><summary>Xem JSON chính xác</summary><pre>{JSON.stringify(preview.payload,null,2)}</pre></details>
        {!preview.hash&&<p role="status">Đang kiểm tra dữ liệu đã lưu và quyền truy cập. Chờ xác nhận trước khi đồng ý gửi.</p>}
        <label className="github-check"><input type="checkbox" disabled={!preview.hash} checked={consent} onChange={e=>setConsent(e.target.checked)}/>Tôi đồng ý gửi đúng dữ liệu trên để biên soạn CV.</label>
        <label className="github-check"><input type="checkbox" checked={partial} onChange={e=>setPartial(e.target.checked)}/>Tôi chấp nhận dùng kết quả đọc một phần nếu repo có lỗi hoặc chạm giới hạn.</label>
        <button className="button primary" disabled={busy||working||!consent} onClick={()=>void run(async()=>{await call(`/cv-builder/drafts/${draft.id}/generate`,'POST',{requestId:requestId('generate:'+draft.id+':'+draft.version+':'+preview.hash+':'+partial),expectedVersion:draft.version,hash:preview.hash,acceptPartial:partial},collection);adopt(await read(draft.id,collection));})}>Biên soạn CV</button>
      </div>}
      {pdfUrl&&<iframe title="PDF preview" src={pdfUrl} style={{width:"100%",height:"70vh",border:0}}/>}
      <div className="panel github-form"><h2>Duyệt và xuất PDF</h2><p>Kiểm tra nội dung từng mục phía trên. PDF dùng đúng nội dung đã lưu và duyệt.</p>
        {dirty&&<div><p role="status">CV hoặc thiết kế có thay đổi chưa lưu. Lưu bản đang xem trước khi xác nhận và duyệt.</p><button className="button secondary" disabled={busy||working} onClick={()=>void run(saveCurrentDraft)}>Lưu thay đổi trước khi duyệt</button></div>}
        <button className="button primary" disabled={busy||working||!profileComplete||!sections.length} onClick={()=>void run(saveAndExportPdf)}>Lưu và tạo PDF A4</button>
        <button className="button secondary" disabled={busy||working||dirty||!profileComplete||!sections.length} onClick={()=>void run(async()=>{
          setPdfUrl(URL.createObjectURL(await previewPdf(draft.id,{expectedVersion:draft.version,profile,selections:Object.entries(choices).map(([id,role])=>({id,role})),sections},collection||draft.id)));
        })}>Xem trước PDF hiện tại</button>
        {latestJobs.filter(j=>j.kind==="export"&&j.state==="COMPLETED"&&j.input_version===draft.version&&!dirty).map(j=><button key={"preview-"+j.id} className="button secondary" disabled={busy} onClick={()=>void run(async()=>{setPdfUrl(URL.createObjectURL(await getPdf(j.id)));})}>Mở PDF đã xuất</button>)}
        {latestJobs.map(j=><p key={j.id}>{j.kind==='export'?'Xuất PDF':'Biên soạn CV'} · {jobStateLabel(j.state)} {j.error_code&&'— kiểm tra nguồn và thử lại bằng lượt mới.'}{j.kind==='export'&&j.state==='COMPLETED'&&j.input_version===draft.version&&!dirty&&<button className="link-button" disabled={busy} onClick={()=>void run(()=>download(j.id,collection,profile.name,profile.targetRole))}>Tải PDF</button>}</p>)}
        <button className="link-button" disabled={busy} onClick={()=>void run(async()=>{adopt(await read(draft.id,collection));})}>Đọc lại trạng thái đã lưu</button>
        <details><summary>Xóa hồ sơ này</summary><p>Xóa nội dung và PDF lưu trên hệ thống. Tệp đã tải ra thiết bị không thể thu hồi.</p><button className="button secondary" disabled={busy} onClick={()=>void run(async()=>{if(!window.confirm('Xóa vĩnh viễn hồ sơ này và PDF đã lưu?'))return;const result=record(await call(`/cv-builder/drafts/${draft.id}`,'DELETE'));setDraft(undefined);await refresh();setNotice(result.deletionPending===true?'Đã xóa hồ sơ khỏi danh sách. PDF đang được dọn khỏi storage; bản ghi sẽ bị xóa sau khi hoàn tất.':'Đã xóa hồ sơ và PDF khỏi cơ sở dữ liệu.');})}>Xác nhận xóa hồ sơ và PDF</button></details>
      </div></div>{livePreview('Bản xem trước dùng cùng mẫu với PDF xuất. Thay đổi chưa lưu không thay thế CV đã duyệt.')}</div></>}
    </>}
  </section>;
}
