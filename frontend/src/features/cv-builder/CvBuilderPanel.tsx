import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, CircleAlert, Clock3, FileCheck2, LoaderCircle } from 'lucide-react';
import { ApiError, record } from '../../shared/api/client';
import { call, download, emptyProfile, getJobStatus, getPdf, loadCvRevisions, loadOptions, loadRepositories, read, string } from './api';
import type { Draft, Evidence, Profile, RepoProjectSource, Section, SkillEntry } from './api';
import { useCursorPrefetch } from '../../shared/hooks/useCursorPrefetch';
import { CvAppearance } from './CvAppearance';
import { RepoPreparation } from './repoPreparation';
import { cvProjectRepoKeys, repositoryKey } from './projectIdentity';
import { isActiveJobState, jobStateLabel } from '../../shared/job-status';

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
function repoProjectSections(items:Evidence[],choices:Record<string,string>,language:Profile['language'],existing:Section[]=[],sources:RepoProjectSource[]=[]):Section[]{
  const groups=new Map<number,Evidence[]>();
  for(const fact of items){if(!['mine','partial'].includes(choices[fact.id])||!['technology','implementation','contribution'].includes(fact.level))continue;const group=groups.get(fact.repositoryId)||[];group.push(fact);groups.set(fact.repositoryId,group);}
  const cvRepos=cvProjectRepoKeys(existing);
  return [...groups].flatMap(([id,facts])=>{
    const sectionId=`repo-project-${id}`,citations=facts.map(f=>`github:${f.id}`);
    const saved=existing.find(section=>section.id===sectionId);
    const project=sources.find(source=>source.repositoryId===id);
    const en=language==='en',name=facts[0].repositoryName||`Repo #${id}`;
    const title=en?'Featured projects':'Dự án nổi bật';
    const skills=[...new Set(facts.map(f=>f.skill))];
    const features:Record<string,string>=en?{api:'API endpoints',testing:'automated tests',database:'database operations',authentication:'authentication',caching:'caching'}:{api:'các API',testing:'kiểm thử tự động',database:'thao tác cơ sở dữ liệu',authentication:'xác thực',caching:'bộ nhớ đệm'};
    const description=project?.description||
      (en?'README content was unavailable. Add a factual description of the project and its main functions.':'Chưa đọc được mô tả đủ căn cứ từ README. Hãy bổ sung dự án làm gì và các chức năng chính.');
    const technologies=skills.filter(skill=>!features[skill]);
    const languages=technologies.filter(skill=>skillCategory(skill)==='programming_language');
    const other=technologies.filter(skill=>skillCategory(skill)!=='programming_language');
    const content=[name,description,
      ...(project?[`${en?'Source':'Nguồn'}: ${project.path} · ${project.sha} · ${project.url}`]:[]),
      ...(languages.length?[`${en?'Languages':'Ngôn ngữ'}: ${languages.join(', ')}`]:[]),
      ...(other.length?[`${en?'Technologies / tools':'Công nghệ / công cụ'}: ${other.join(', ')}`]:[]),
      ...(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(name)?[`GitHub: https://github.com/${name}`]:[])].join('\n');
    const unchanged=Boolean(saved&&saved.title===title&&JSON.stringify(saved.citations)===JSON.stringify(citations)&&
      (!project||(saved.content.includes(project.sha)&&saved.content.includes(project.path))));
    // The same repository is already a project in the old CV. Keep selected
    // skills/evidence, but do not add an automatic duplicate project block.
    // An explicitly edited saved block remains available to the owner.
    const repo=repositoryKey(name,project?.url);
    if(repo&&cvRepos.has(repo)&&(!saved||saved.content===content))return [];
    return [unchanged?saved!:{id:sectionId,title,content,citations}];
  });
}
export function CvBuilderPanel({onGithub,active=true}:{onGithub:()=>void;active?:boolean}){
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
  const alive=useRef(true),pending=useRef<{key:string;id:string}|undefined>(undefined);
  const saveInFlight=useRef(false);
  const editorEpoch=useRef(0);
  const preparation=useRef(new RepoPreparation((id,repositoryIds,sourceKey)=>call('/github/jobs','POST',{id,...(sourceKey?{cvRevisionId:sourceKey}:{}),repositoryIds},id)));
  const selectionKey=JSON.stringify([...selected].sort((a,b)=>a-b));
  const selectedKeyRef=useRef(selectionKey);selectedKeyRef.current=selectionKey;
  const readTiming=useRef<{id:string;started:number}|undefined>(undefined);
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
    const hasGeneratedDraft=d.comparison.some(f=>f.coverage==='not_applicable')||d.jobs.some(job=>job.kind==='generate'&&job.state==='COMPLETED')||d.sections.some(section=>section.id.startsWith('repo-project-'));
    const repoProjects=hasGeneratedDraft?repoProjectSections(d.comparison,selected,d.profile.language,d.sections,d.projectSources):[];
    const repoProjectsChanged=JSON.stringify(d.sections.filter(section=>section.id.startsWith('repo-project-')))!==JSON.stringify(repoProjects);
    const baseSections=restored?[...d.sections,{id:'restored-github-selection',title:d.profile.language==='en'?'Project skills':'Kỹ năng từ dự án',content:[...new Set(missing.map(f=>f.skill))].join(', '),citations:missing.map(f=>'github:'+f.id)}]:d.sections;
    const sectionsWithProjects=baseSections.filter(s=>!s.id.startsWith('repo-project-'));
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
  useEffect(()=>{alive.current=true;void run(refresh);return()=>{alive.current=false;};},[]);
  const latestJobs=draft?.jobs.filter((j,i,all)=>all.findIndex(other=>other.kind===j.kind)===i)||[];
  const latestExport=latestJobs.find(job=>job.kind==='export');
  const exportIsCurrent=latestExport?.state==='COMPLETED'&&latestExport.input_version===draft?.version&&!dirty;
  const exportStatus=!latestExport
    ? {tone:'idle',title:'Chưa xuất PDF',detail:'Bản CV này chưa có tệp PDF được tạo.'}
    : latestExport.state==='QUEUED'
      ? {tone:'pending',title:'PDF đang chờ xử lý',detail:'Hệ thống đã nhận yêu cầu; chưa thể tải tệp.'}
      : latestExport.state==='RUNNING'
        ? {tone:'working',title:'PDF đang được tạo',detail:'Giữ nguyên bản CV này cho đến khi trạng thái hoàn tất.'}
        : latestExport.state==='COMPLETED'&&exportIsCurrent
          ? {tone:'complete',title:'PDF đã hoàn tất',detail:'Tệp PDF khớp với dữ liệu CV đã duyệt và sẵn sàng tải.'}
          : latestExport.state==='COMPLETED'
            ? {tone:'stale',title:'PDF đã hoàn tất nhưng là bản cũ',detail:'Dữ liệu CV hoặc phiên bản đã thay đổi; hãy duyệt và xuất lại.'}
            : {tone:'failed',title:'Xuất PDF chưa hoàn tất',detail:'Lượt xuất trước gặp lỗi; hãy tạo lại PDF sau khi kiểm tra dữ liệu.'};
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
      const rest=previous.filter(s=>!['confirmed-github-selection','restored-github-selection'].includes(s.id)&&!s.id.startsWith('repo-project-'));
      const generated=draft?.comparison.some(f=>f.coverage==='not_applicable')||draft?.jobs.some(job=>job.kind==='generate'&&job.state==='COMPLETED')||previous.some(section=>section.id.startsWith('repo-project-'));
      const projects=draft&&generated?repoProjectSections(draft.comparison,next,profile.language,previous,draft.projectSources):[];
      return [...rest,...(eligible.length?[{id:'confirmed-github-selection',title:profile.language==='en'?'Project skills':'Kỹ năng từ dự án',content:[...new Set(eligible.map(f=>f.skill))].join(', '),citations:eligible.map(f=>'github:'+f.id)}]:[]),...projects];
    });
    changed();
  }
  function changeLanguage(language:Profile['language']){
    setProfile(previous=>({...previous,language}));
    setSections(previous=>{
      const base=previous.filter(section=>!section.id.startsWith('repo-project-'))
        .map(section=>localizedSection(section,language));
      const projects=draft?repoProjectSections(draft.comparison,choices,language,previous,draft.projectSources):[];
      return [...base,...projects];
    });
    changed();
  }
  function editSkillCategory(category:SkillEntry['category'],value:string){
    const names=[...new Set(value.split(/[\n,;]/).map(name=>name.trim()).filter(Boolean))];
    setProfile(previous=>({...previous,skills:[...previous.skills.filter(skill=>skill.category!==category||skill.source!=='user'),...names.map(name=>({name,category,source:'user' as const}))]}));changed();
  }
  function changed(){editorEpoch.current++;setPdfUrl(undefined);setDirty(true);setPreview(undefined);setConsent(false);}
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
  return <section className="cv-builder github-panel">
    <div className={`cv-export-status cv-export-status--${exportStatus.tone}`} aria-live="polite">
      <span className="cv-export-status-icon" aria-hidden="true">
        {exportStatus.tone==='complete'?<CheckCircle2/>:exportStatus.tone==='failed'||exportStatus.tone==='stale'?<CircleAlert/>:exportStatus.tone==='working'?<LoaderCircle className="cv-export-spinner"/>:exportStatus.tone==='pending'?<Clock3/>:<FileCheck2/>}
      </span>
      <div><strong>{exportStatus.title}</strong><span>{exportStatus.detail}</span>{latestExport&&<small>Phiên bản dữ liệu: {latestExport.input_version??'không xác định'}</small>}</div>
    </div>
    <div className="page-heading"><div><span className="eyebrow">TỪ DỰ ÁN ĐẾN HỒ SƠ</span><h1>Tạo CV từ GitHub</h1><p>Xác nhận phần bạn thực hiện, hoàn thiện nội dung và duyệt trước khi xuất PDF.</p></div></div>
    {error&&<p role="alert" className="match-error">{error} <button className="link-button" disabled={busy} onClick={()=>void run(refresh)}>Tải lại</button></p>}
    {(notice||busy)&&<p role="status">{busy?'Đang lưu hoặc kiểm tra dữ liệu…':notice}</p>}
    <div className="panel github-form"><h2>1. Repo và CV đầu vào</h2>
      {!options&&<p>Đang tải hồ sơ…</p>}
      {options&&!options.connected&&<p>{options.configured?'Phiên GitHub chưa liên kết hoặc đã hết hạn. Hãy liên kết lại trước khi đọc/tạo hồ sơ.':'Máy chủ chưa cấu hình GitHub App.'} <button className="link-button" onClick={onGithub}>Mở liên kết GitHub</button></p>}
      <fieldset disabled={busy||!options?.connected}><legend>Chọn tối đa 3 repo để thu thập</legend>{repos.items.map(r=><label className="github-check" key={r.id}><input type="checkbox" checked={selected.includes(r.id)} disabled={!selected.includes(r.id)&&selected.length>=3} onChange={e=>setSelected(old=>e.target.checked?[...old,r.id]:old.filter(id=>id!==r.id))}/>{r.name}</label>)}</fieldset>
      {repos.moreAvailable&&<button className="button secondary" disabled={busy||repos.loading&&!repos.readyCount} onClick={showMoreRepos}>{repos.readyCount?'Xem thêm 5 repo':repos.loading?'Đang tải repo…':'Tải thêm 5 repo từ GitHub'}</button>}
      {repos.error&&<button className="button secondary" onClick={repos.retry}>Thử tải tiếp danh sách repo</button>}
      {repos.limited&&<p className="caption">Danh sách repo bị giới hạn bởi quyền truy cập hoặc API.</p>}
      <button className="button secondary" aria-busy={githubReading} disabled={busy||githubReading||!selected.length||!options?.connected} onClick={()=>void run(readSelectedRepos)}>{githubReading&&<LoaderCircle className="parser-spinner" size={16}/>} {githubReading?'Đang đọc GitHub…':'Đọc repo đã chọn'}</button>
      <label>Lượt GitHub<select value={collection} onChange={e=>setCollection(e.target.value)} disabled={busy}><option value="">Chọn lượt thu thập</option>{options?.collections.map(j=><option key={j.id} value={j.id}>{j.id.slice(0,8)} · {jobStateLabel(j.state)}</option>)}</select></label>
      {githubReading&&<div className="cv-reading-status" role="status" aria-live="polite"><LoaderCircle className="parser-spinner" size={17}/> <span>GitHub đang được đọc. Nút tạo hồ sơ sẽ mở khi bằng chứng sẵn sàng.</span>{collectionProgress!==null&&<div className="github-progress" role="progressbar" aria-label="Tiến độ đọc repo GitHub" aria-valuemin={0} aria-valuemax={100} aria-valuenow={collectionProgress}><span style={{width:`${collectionProgress}%`}} /><strong>{collectionProgress}% repo đã đọc</strong></div>}</div>}
      {Boolean(options?.collections.length)&&<section className="cv-collections" aria-label="Lượt GitHub đã lưu"><div className="cv-collections-heading"><h3>Lượt GitHub đã lưu</h3><label className="cv-select-all"><input type="checkbox" checked={allCollectionsSelected} onChange={event=>setSelectedCollections(event.target.checked?options?.collections.map(job=>job.id)||[]:[])}/>Chọn tất cả ({options?.collections.length})</label></div>
        {options?.collections.map(job=><div className="cv-collection-row" key={job.id}>
          <label><input type="checkbox" checked={selectedCollections.includes(job.id)} onChange={event=>setSelectedCollections(old=>event.target.checked?[...old,job.id]:old.filter(id=>id!==job.id))}/><span>{job.id.slice(0,8)}</span><span className="cv-collection-state">{jobStateLabel(job.state)}</span></label>
          <button className="link-button" disabled={busy} onClick={()=>setCollection(job.id)}>Mở lượt</button>
        </div>)}
        <div className="cv-collection-actions"><button className="button secondary" disabled={busy||!selectedCollections.length} onClick={()=>void run(()=>deleteGithubJobs(selectedCollections))}>Xóa đã chọn ({selectedCollections.length})</button><button className="button danger" disabled={busy} onClick={()=>void run(()=>deleteGithubJobs())}>Xóa tất cả lượt đã lưu</button></div>
      </section>}
      <label>CV gốc<select value={cv} onChange={e=>setCv(e.target.value)} disabled={busy}><option value="">Tôi chưa có CV — tạo mới</option>{cvs.items.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      {cvs.moreAvailable&&<button className="button secondary" disabled={busy||cvs.readyCount===0} onClick={showMoreCvs}>{cvs.readyCount?'Xem thêm 20 CV':'Đang tải CV…'}</button>}
      {cvs.error&&<button className="button secondary" onClick={cvs.retry}>Thử tải tiếp danh sách CV</button>}
      {cv&&<p className="caption">CV cũ chỉ làm nguồn nội dung; hồ sơ mới sẽ theo mẫu infographic và không ghi đè bản gốc.</p>}
      <button className="button primary" disabled={busy||!options?.connected||!collectionReady} onClick={()=>void run(async()=>{const id=crypto.randomUUID();await call('/cv-builder/drafts','POST',{id,githubJobId:collection,...(cv?{cvRevisionId:cv}:{})},collection);const loaded=await read(id,collection);adopt(loaded);setOptions(old=>old?({...old,drafts:[{id:loaded.id,name:loaded.profile.name||'CV chưa đặt tên',targetRole:loaded.profile.targetRole},...old.drafts.filter(d=>d.id!==loaded.id)]}):old);})}>Tạo hồ sơ từ bằng chứng</button>
    </div>
    <div className="panel cv-saved-list"><h2>Hồ sơ đã lưu</h2>{options?.drafts.map(d=><div className="github-toolbar cv-saved-row" key={d.id}>
      <button className="button secondary" disabled={busy} onClick={()=>void run(async()=>{adopt(await read(d.id));})}>{d.name||'CV chưa đặt tên'}{d.targetRole?` · ${d.targetRole}`:''} · {d.id.slice(0,8)}</button>
      <button className="link-button" disabled={busy} onClick={()=>void run(async()=>{
        if(!window.confirm('Xóa vĩnh viễn hồ sơ này và PDF đã lưu?'))return;
        const result=record(await call(`/cv-builder/drafts/${d.id}`,'DELETE'));
        if(draft?.id===d.id){setDraft(undefined);setPdfUrl(undefined);}
        await refresh();setNotice(result.deletionPending===true?'Đã xóa hồ sơ khỏi danh sách. PDF đang được dọn khỏi storage; bản ghi sẽ bị xóa sau khi hoàn tất.':'Đã xóa hồ sơ và PDF khỏi cơ sở dữ liệu.');
      })}>Xóa hồ sơ</button>
    </div>)}</div>
    {draft&&<>
      <fieldset disabled={busy||working} className="panel github-form"><legend>2. Xác nhận bằng chứng và thông tin</legend>
        {evidenceGroups.map(group=><section className="cv-evidence-group" key={group.id}><header><h3>{group.name}</h3><span title={`Commit ${group.sha}`}>Commit {group.sha.slice(0,7)}</span></header>
          {group.items.map(f=><article className="cv-evidence-item" key={f.id}><div className="cv-evidence-line"><label className="cv-evidence-choice"><input type="checkbox" checked={f.id in choices} onChange={e=>{const next={...choices};if(e.target.checked)next[f.id]='unsure';else delete next[f.id];selectSkills(next);}}/><strong>{f.skill}</strong></label><span className={`cv-evidence-status cv-evidence-status--${coverageClass[f.coverage]||'neutral'}`}>{labels[f.coverage]||'Chưa rõ'}</span></div>
            <div className="cv-evidence-meta"><span>{levels[f.level]||'Kỹ năng'}</span>{f.path&&<span title={f.path}>{fileName(f.path)}</span>}</div>
            {f.id in choices&&<select aria-label={`Vai trò ${f.skill}`} value={choices[f.id]} onChange={e=>selectSkills({...choices,[f.id]:e.target.value})}>{Object.entries(roles).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select>}
          </article>)}
        </section>)}
        {!draft.comparison.length&&<p>Chưa tìm thấy kỹ năng trong phạm vi đã đọc; bạn có thể bổ sung thông tin tự khai.</p>}
        <p className="caption">Thông tin liên hệ đều tùy chọn. Chỉ họ tên và vị trí mục tiêu cần có để biên soạn.</p>
        <label>Họ tên *<input required value={profile.name} maxLength={150} onChange={e=>{setProfile(p=>({...p,name:e.target.value}));changed();}}/></label>
        <label>Vị trí mục tiêu *<input required value={profile.targetRole} maxLength={150} onChange={e=>{setProfile(p=>({...p,targetRole:e.target.value}));changed();}}/></label>
        <div className="cv-contact-grid">{([['phone','Điện thoại','VD: 0901 234 567'],['email','Email','VD: ban@example.com'],['address','Địa chỉ','VD: TP. Hồ Chí Minh'],['github','GitHub','https://github.com/ten-cua-ban'],['linkedin','LinkedIn','https://linkedin.com/in/ten-cua-ban'],['website','Website','https://ten-cua-ban.dev'],['other','Thông tin khác','Thông tin liên hệ bổ sung']] as const).map(([key,label,placeholder])=><label key={key}>{label}<input placeholder={placeholder} value={profile.contact[key]} maxLength={key==='other'?500:300} onChange={e=>{setProfile(p=>({...p,contact:{...p.contact,[key]:e.target.value}}));changed();}}/></label>)}</div>
        {([['summary','Giới thiệu bản thân',3000],['experience','Kinh nghiệm làm việc',6000],['education','Học vấn',5000],['projects','Dự án và vai trò của bạn',10000],['achievements','Thành tích và hoạt động',5000],['languages','Ngoại ngữ',2000]] as const).map(([key,label,maxLength])=><label key={key}>{label} (tùy chọn)<textarea rows={key==='summary'?3:5} maxLength={maxLength} value={profile[key]} onChange={e=>{setProfile(p=>({...p,[key]:e.target.value}));changed();}}/></label>)}
        <h3>Kỹ năng</h3>
        {([['programming_language','Ngôn ngữ lập trình'],['framework_technology','Framework và công nghệ'],['tool_other','Công cụ và khác']] as const).map(([category,label])=><div key={category}><label>{label}<textarea rows={2} placeholder="Ngăn cách bằng dấu phẩy hoặc xuống dòng" value={profile.skills.filter(skill=>skill.category===category&&skill.source==='user').map(skill=>skill.name).join(', ')} onChange={e=>editSkillCategory(category,e.target.value)}/></label><p className="caption">Từ repo đã xác nhận: {profile.skills.filter(skill=>skill.category===category&&skill.source==='github').map(skill=>skill.name).join(', ')||'Chưa có'}</p></div>)}
        {profile.skills.some(skill=>skill.activityMonths)&&<p className="caption">Số tháng hoạt động là ước tính từ các tháng có commit/PR trong phạm vi đã đọc; đây không phải thời gian làm việc hay số năm kinh nghiệm.</p>}
        {!profileComplete&&<p role="status">Để biên soạn và xuất PDF, hãy bổ sung: {missingProfileFields.join(', ')}.</p>}
        <label>Ngôn ngữ CV<select value={profile.language} onChange={e=>changeLanguage(e.target.value==='en'?'en':'vi')}><option value="vi">Tiếng Việt</option><option value="en">English</option></select></label>
        <p className="caption">Chọn kỹ năng và xác nhận vai trò “Tôi thực hiện” hoặc “Tôi tham gia một phần” để đưa vào CV. Công nghệ chỉ xuất hiện trong repo được ghi nhận là kỹ năng bạn tự xác nhận, không phải bằng chứng đã triển khai. Vai trò “Chưa chắc” hoặc “Không phải phần của tôi” chưa được đưa vào.</p>
      </fieldset>
      <fieldset disabled={busy||working} className="panel github-form"><legend>3. Nội dung CV · bản nháp hiện tại</legend>
        <p>Kỹ năng được đưa vào CV: {draft.comparison.filter(f=>['mine','partial'].includes(choices[f.id])&&['technology','implementation','contribution'].includes(f.level)).map(f=>f.skill).join(', ')||'Chưa có kỹ năng đủ xác nhận. Hãy chọn vai trò ở mục 2.'}</p>
        {sections.map((s,i)=><article key={s.id}><label>Tên mục<input value={s.title} maxLength={150} onChange={e=>{setSections(old=>old.map((v,n)=>n===i?{...v,title:e.target.value}:v));changed();}}/></label><label>Nội dung<textarea rows={6} maxLength={10000} value={s.content} onChange={e=>{setSections(old=>old.map((v,n)=>n===i?{...v,content:e.target.value}:v));changed();}}/></label><small>Nguồn kỹ năng: {s.citations.join(', ')}</small>{s.id.startsWith('repo-project-')&&draft.projectSources.filter(source=>s.content.includes(source.sha)&&s.content.includes(source.path)).map(source=><p key={source.repositoryId}><a href={source.url} target="_blank" rel="noreferrer">Mở {source.name} tại README đã đọc ({source.sha.slice(0,7)})</a></p>)}<button className="link-button" onClick={()=>{setSections(old=>old.filter((_,n)=>n!==i));changed();}}>Bỏ mục này</button></article>)}
        <button className="button secondary" disabled={sections.length>=30} onClick={()=>{setSections(old=>[...old,{id:crypto.randomUUID(),title:'Thông tin bổ sung',content:profile.projects||profile.education||'Bổ sung nội dung',citations:['user:projects','user:education']}]);changed();}}>Thêm mục tự khai</button>
        <button className="button" disabled={!dirty} onClick={()=>void run(saveCurrentDraft)}>Lưu thay đổi</button>
        <button className="button secondary" disabled={dirty||!profileComplete} onClick={()=>void run(async()=>{setPreview({hash:'',payload:{profile,sections,selections:Object.entries(choices).map(([id,role])=>({id,role}))}});setConsent(false);try{const r=record(await call(`/cv-builder/drafts/${draft.id}/preview`,'POST',{expectedVersion:draft.version},collection));setPreview({hash:string(r.hash),payload:r.payload});}catch(e){setPreview(undefined);throw e;}})}>Xem dữ liệu gửi AI</button>
      </fieldset>
      <CvAppearance key={draft.id} draftId={draft.id} version={draft.version} profile={profile} sections={sections} selections={Object.entries(choices).map(([id,role])=>({id,role}))} workflowId={collection||draft.id} disabled={busy||Boolean(working)} dirty={dirty} onSave={()=>void run(saveCurrentDraft)} onChange={patch=>{const next={...profile,...patch};if(JSON.stringify(next)!==JSON.stringify(profile)){setProfile(next);changed();}}}/>
      {preview&&!dirty&&<div className="panel github-form"><h2>Duyệt dữ liệu gửi Google Gemini</h2><details><summary>Xem JSON chính xác</summary><pre>{JSON.stringify(preview.payload,null,2)}</pre></details>
        {!preview.hash&&<p role="status">Đang kiểm tra dữ liệu đã lưu và quyền truy cập. Chờ xác nhận trước khi đồng ý gửi.</p>}
        <label className="github-check"><input type="checkbox" disabled={!preview.hash} checked={consent} onChange={e=>setConsent(e.target.checked)}/>Tôi đồng ý gửi đúng dữ liệu trên để biên soạn CV.</label>
        <label className="github-check"><input type="checkbox" checked={partial} onChange={e=>setPartial(e.target.checked)}/>Tôi chấp nhận dùng kết quả đọc một phần nếu repo có lỗi hoặc chạm giới hạn.</label>
        <button className="button primary" disabled={busy||working||!consent} onClick={()=>void run(async()=>{await call(`/cv-builder/drafts/${draft.id}/generate`,'POST',{requestId:requestId('generate:'+draft.id+':'+draft.version+':'+preview.hash+':'+partial),expectedVersion:draft.version,hash:preview.hash,acceptPartial:partial},collection);adopt(await read(draft.id,collection));})}>Biên soạn CV</button>
      </div>}
      {pdfUrl&&<iframe title="PDF preview" src={pdfUrl} style={{width:"100%",height:"70vh",border:0}}/>}
      <div className="panel github-form"><h2>4. Duyệt và xuất PDF</h2><p>Kiểm tra nội dung từng mục phía trên. PDF dùng đúng nội dung đã lưu và duyệt.</p>
        {dirty&&<div><p role="status">CV hoặc thiết kế có thay đổi chưa lưu. Lưu bản đang xem trước khi xác nhận và duyệt.</p><button className="button secondary" disabled={busy||working} onClick={()=>void run(saveCurrentDraft)}>Lưu thay đổi trước khi duyệt</button></div>}
        <button className="button primary" disabled={busy||working||!profileComplete||!sections.length} onClick={()=>void run(saveAndExportPdf)}>Lưu và tạo PDF A4</button>
        {latestJobs.filter(j=>j.kind==="export"&&j.state==="COMPLETED"&&j.input_version===draft.version&&!dirty).map(j=><button key={"preview-"+j.id} className="button secondary" disabled={busy} onClick={()=>void run(async()=>{setPdfUrl(URL.createObjectURL(await getPdf(j.id)));})}>PDF preview</button>)}
        {latestJobs.map(j=><p key={j.id}>{j.kind==='export'?'Xuất PDF':'Biên soạn CV'} · {jobStateLabel(j.state)} {j.error_code&&'— kiểm tra nguồn và thử lại bằng lượt mới.'}{j.kind==='export'&&j.state==='COMPLETED'&&j.input_version===draft.version&&!dirty&&<button className="link-button" disabled={busy} onClick={()=>void run(()=>download(j.id,collection,profile.name,profile.targetRole))}>Tải PDF</button>}</p>)}
        <button className="link-button" disabled={busy} onClick={()=>void run(async()=>{adopt(await read(draft.id,collection));})}>Đọc lại trạng thái đã lưu</button>
        <details><summary>Xóa hồ sơ này</summary><p>Xóa nội dung và PDF lưu trên hệ thống. Tệp đã tải ra thiết bị không thể thu hồi.</p><button className="button secondary" disabled={busy} onClick={()=>void run(async()=>{if(!window.confirm('Xóa vĩnh viễn hồ sơ này và PDF đã lưu?'))return;const result=record(await call(`/cv-builder/drafts/${draft.id}`,'DELETE'));setDraft(undefined);await refresh();setNotice(result.deletionPending===true?'Đã xóa hồ sơ khỏi danh sách. PDF đang được dọn khỏi storage; bản ghi sẽ bị xóa sau khi hoàn tất.':'Đã xóa hồ sơ và PDF khỏi cơ sở dữ liệu.');})}>Xác nhận xóa hồ sơ và PDF</button></details>
      </div>
    </>}
  </section>;
}
