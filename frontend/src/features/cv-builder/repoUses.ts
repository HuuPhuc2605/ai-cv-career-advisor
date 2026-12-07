type SectionLike = { id:string; content:string };

export const USES_PREFIX='repo-uses-';
const BULLET='• ';

export function isRepoUses(section:{id:string}){return section.id.startsWith(USES_PREFIX);}

/**
 * Technology bullets for one repository project. Generated `repo-uses-<id>` sections win;
 * otherwise the bullets already saved inside the project section are carried over, so
 * re-selecting skills or switching language does not drop reviewed text.
 */
export function repoUseLines(repositoryId:number, existing:SectionLike[], saved?:SectionLike):string[]{
  const uses=existing.find(section=>section.id===`${USES_PREFIX}${repositoryId}`);
  const source=uses?.content??saved?.content??'';
  return source.split('\n').map(line=>line.trim()).filter(line=>line.startsWith(BULLET));
}

export function usesHeading(language:'vi'|'en'){return language==='en'?'Technology experience:':'Kinh nghiệm công nghệ:';}

/** A generated bullet set that the saved project section does not contain yet must replace it. */
export function hasNewUses(repositoryId:number, existing:SectionLike[], saved?:SectionLike){
  const uses=existing.find(section=>section.id===`${USES_PREFIX}${repositoryId}`);
  return Boolean(uses&&saved&&!repoUseLines(repositoryId,existing).every(line=>saved.content.includes(line)));
}

export type EvidenceLink = {path:string;route?:string;detail?:string;url:string};
export type ApplicationRole = 'messaging'|'database'|'caching'|'authentication'|'ui'|'testing'|'containerization'|'realtime';
export type RepoApplication = {skill:string;role:ApplicationRole;areas:{name:string;evidence:EvidenceLink[]}[]};
/** What the reviewer can check in the repository: functional areas, where brokers/databases are applied, and where each skill is used. */
export type RepoEvidence = {repositoryId:number;name:string;sha:string;httpRoutes?:boolean;resources:{name:string;evidence:EvidenceLink[]}[];applications:RepoApplication[];usages:{skill:string;evidence:EvidenceLink[]}[]};

// Mirrors the Advisor rule for collections read before demo endpoints were filtered.
const DEMO=new Set(['hello','hi','ping','pong','demo','sample','samples','example','examples','greeting','greetings','welcome','call','foo','bar','baz','info','echo','dummy','temp','tmp','playground']);
const isDemoResource=(name:string)=>name.split(' ').some(word=>DEMO.has(word)||word.length<2);
const safePath=(value:unknown)=>typeof value==='string'&&value.length>0&&value.length<=500&&!value.includes('..')&&!/^[a-z]+:/i.test(value);
function evidenceLink(name:string,sha:string,raw:unknown):EvidenceLink|undefined{
  const item=raw&&typeof raw==='object'?raw as Record<string,unknown>:{};
  if(!safePath(item.path))return undefined;
  const path=item.path as string,route=typeof item.route==='string'&&item.route.length<=120?item.route:undefined;
  const detail=typeof item.detail==='string'&&/^[A-Za-z][A-Za-z0-9_.:-]{0,79}$/.test(item.detail)?item.detail:undefined;
  return {path,...(route?{route}:{}),...(detail?{detail}:{}),url:`https://github.com/${name}/blob/${sha}/${path.split('/').map(encodeURIComponent).join('/')}`};
}
/** Repository evidence as stored by the GitHub collection; malformed entries are dropped, never shown. */
export function parseRepoEvidence(repos:unknown[]):RepoEvidence[]{
  return repos.flatMap(value=>{
    const repo=value&&typeof value==='object'?value as Record<string,unknown>:{};
    const name=repo.name,sha=repo.sha,repositoryId=repo.repositoryId;
    if(typeof name!=='string'||!/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(name)||typeof sha!=='string'||!/^[0-9a-f]{40}$/i.test(sha)||typeof repositoryId!=='number')return [];
    const raw=repo.resources&&typeof repo.resources==='object'?(repo.resources as Record<string,unknown>).items:undefined;
    const resources=(Array.isArray(raw)?raw:[]).slice(0,20).flatMap(item=>{
      const entry=item&&typeof item==='object'?item as Record<string,unknown>:{};
      if(typeof entry.name!=='string'||!/^[a-z][a-z0-9 ]{1,30}$/.test(entry.name)||isDemoResource(entry.name))return [];
      const evidence=(Array.isArray(entry.evidence)?entry.evidence:[]).slice(0,3).flatMap(e=>evidenceLink(name,sha,e)??[]);
      return evidence.length?[{name:entry.name,evidence}]:[];
    });
    const rawApplications=repo.applications&&typeof repo.applications==='object'&&!Array.isArray(repo.applications)?repo.applications as Record<string,unknown>:{};
    const applications=Object.entries(rawApplications).flatMap(([skill,value]):RepoApplication[]=>{
      const entry=value&&typeof value==='object'?value as Record<string,unknown>:{};
      const role=entry.role;
      if(!APPLICATION_SKILLS[skill]||APPLICATION_ROLES[skill]!==role)return [];
      const areas=(Array.isArray(entry.areas)?entry.areas:[]).slice(0,8).flatMap(item=>{
        const area=item&&typeof item==='object'?item as Record<string,unknown>:{};
        if(typeof area.name!=='string'||!/^[a-z][a-z0-9 ]{1,30}$/.test(area.name))return [];
        const evidence=(Array.isArray(area.evidence)?area.evidence:[]).slice(0,3).flatMap(e=>evidenceLink(name,sha,e)??[]);
        return evidence.length?[{name:area.name,evidence}]:[];
      });
      return areas.length?[{skill,role:APPLICATION_ROLES[skill],areas}]:[];
    });
    const usages=(Array.isArray(repo.findings)?repo.findings:[]).flatMap(item=>{
      const finding=item&&typeof item==='object'?item as Record<string,unknown>:{};
      if(typeof finding.skill!=='string')return [];
      const places=Array.isArray(finding.locations)&&finding.locations.length?finding.locations:[{path:finding.path}];
      const evidence=places.slice(0,5).flatMap(e=>evidenceLink(name,sha,e)??[]);
      return evidence.length?[{skill:finding.skill,evidence}]:[];
    });
    return [{repositoryId,name,sha,httpRoutes:(repo.resources as Record<string,unknown>|undefined)?.httpRoutes===true,resources,applications,usages}];
  });
}

const API_FRAMEWORKS:Record<string,string>={spring:'Spring',express:'Express',fastapi:'FastAPI',django:'Django',flask:'Flask'};
const MAX_SENTENCE_RESOURCES=12;
type FactLike={skill:string;level:string;role?:string};

function joinList(values:string[],language:'vi'|'en'){
  if(values.length<2)return values.join('');
  return `${values.slice(0,-1).join(', ')}${language==='en'?' and ':' và '}${values[values.length-1]}`;
}

const AREA_LABELS:Record<string,{vi:string;en:string}>={admin:{vi:'quản trị',en:'administration'},auth:{vi:'xác thực',en:'authentication'}};
/** Display name of a functional area; 'admin' and 'auth' are grouped areas, not route words. */
export function resourceLabel(name:string,language:'vi'|'en'){return AREA_LABELS[name]?.[language]??name;}

/**
 * "Xây dựng RESTful API cho tour, booking và quản trị bằng Spring" from route/controller evidence.
 * Only for a confirmed API framework with implementation evidence; resource names are exactly
 * those found in the repository, and RESTful only when HTTP method routes were seen.
 */
export function resourceSentence(evidence:RepoEvidence|undefined,facts:FactLike[],language:'vi'|'en'):string{
  if(!evidence?.resources.length)return '';
  const frameworks=[...new Set(facts.filter(f=>API_FRAMEWORKS[f.skill]&&['implementation','contribution'].includes(f.level)).map(f=>API_FRAMEWORKS[f.skill]))];
  if(!frameworks.length)return '';
  const partial=facts.filter(f=>API_FRAMEWORKS[f.skill]).every(f=>f.role==='partial');
  const names=evidence.resources.slice(0,MAX_SENTENCE_RESOURCES).map(r=>resourceLabel(r.name,language));
  const api=evidence.httpRoutes?(language==='en'?'RESTful APIs':'RESTful API'):(language==='en'?'APIs':'các API');
  return language==='en'
    ? `${partial?'Contributed to building':'Built'} ${api} for ${joinList(names,language)} with ${joinList(frameworks,language)}`
    : `${partial?'Tham gia xây dựng':'Xây dựng'} ${api} cho ${joinList(names,language)} bằng ${joinList(frameworks,language)}`;
}

const APPLICATION_SKILLS:Record<string,string>={rabbitmq:'RabbitMQ',kafka:'Kafka',mysql:'MySQL',postgresql:'PostgreSQL',mongodb:'MongoDB',
  redis:'Redis',jwt:'JWT','spring-security':'Spring Security',react:'React',junit:'JUnit',jest:'Jest',vitest:'Vitest',pytest:'pytest',
  docker:'Docker',socketio:'Socket.IO'};
// Mirrors the Advisor's skill → role table; any other pairing is dropped.
const APPLICATION_ROLES:Record<string,ApplicationRole>={rabbitmq:'messaging',kafka:'messaging',mysql:'database',postgresql:'database',
  mongodb:'database',redis:'caching',jwt:'authentication','spring-security':'authentication',react:'ui',junit:'testing',jest:'testing',
  vitest:'testing',pytest:'testing',docker:'containerization',socketio:'realtime'};
const APPLICATION_TEXT:Record<ApplicationRole,Record<'vi'|'en',[string,string]>>={
  messaging:{vi:['Áp dụng {skill} để xử lý bất đồng bộ cho {areas}','Tham gia áp dụng {skill} để xử lý bất đồng bộ cho {areas}'],
    en:['Applied {skill} for asynchronous messaging in {areas}','Contributed to applying {skill} for asynchronous messaging in {areas}']},
  database:{vi:['Thiết kế lưu trữ dữ liệu {skill} cho {areas}','Tham gia thiết kế lưu trữ dữ liệu {skill} cho {areas}'],
    en:['Designed {skill} data storage for {areas}','Contributed to designing {skill} data storage for {areas}']},
  caching:{vi:['Sử dụng {skill} để lưu đệm dữ liệu cho {areas}','Tham gia sử dụng {skill} để lưu đệm dữ liệu cho {areas}'],
    en:['Used {skill} to cache data for {areas}','Contributed to caching data for {areas} with {skill}']},
  authentication:{vi:['Áp dụng {skill} để xác thực truy cập cho {areas}','Tham gia áp dụng {skill} để xác thực truy cập cho {areas}'],
    en:['Applied {skill} for authentication in {areas}','Contributed to applying {skill} for authentication in {areas}']},
  ui:{vi:['Xây dựng giao diện {skill} cho {areas}','Tham gia xây dựng giao diện {skill} cho {areas}'],
    en:['Built the {skill} interface for {areas}','Contributed to building the {skill} interface for {areas}']},
  testing:{vi:['Viết kiểm thử tự động bằng {skill} cho {areas}','Tham gia viết kiểm thử tự động bằng {skill} cho {areas}'],
    en:['Wrote automated {skill} tests for {areas}','Contributed automated {skill} tests for {areas}']},
  containerization:{vi:['Đóng gói container cho {areas} bằng {skill}','Tham gia đóng gói container cho {areas} bằng {skill}'],
    en:['Packaged containers for {areas} with {skill}','Contributed to packaging containers for {areas} with {skill}']},
  realtime:{vi:['Áp dụng {skill} để cập nhật thời gian thực cho {areas}','Tham gia áp dụng {skill} để cập nhật thời gian thực cho {areas}'],
    en:['Applied {skill} for real-time updates in {areas}','Contributed to applying {skill} for real-time updates in {areas}']},
};
const ROLE_LABELS:Record<ApplicationRole,string>={messaging:'hàng đợi / topic',database:'entity / bảng dữ liệu',
  caching:'cache / key',authentication:'route / chức năng được bảo vệ',ui:'trang / route giao diện',
  testing:'tệp kiểm thử',containerization:'service / Dockerfile',realtime:'sự kiện / namespace'};
/** Display label of an application role on the review screen. */
export function applicationRoleLabel(role:ApplicationRole){return ROLE_LABELS[role];}
export function applicationSkillName(skill:string){return APPLICATION_SKILLS[skill]??skill;}

/**
 * "Áp dụng RabbitMQ để xử lý bất đồng bộ cho order và notification" for each confirmed broker/database
 * with implementation evidence; area names are exactly those found in the repository. Mirrors the
 * Builder's templates and is used when no generated bullets exist yet.
 */
export function applicationSentences(evidence:RepoEvidence|undefined,facts:FactLike[],language:'vi'|'en'):string[]{
  return (evidence?.applications??[]).flatMap(application=>{
    const confirmed=facts.filter(f=>f.skill===application.skill&&['implementation','contribution'].includes(f.level));
    if(!confirmed.length)return [];
    const partial=confirmed.every(f=>f.role==='partial');
    const areas=joinList(application.areas.map(area=>resourceLabel(area.name,language)),language);
    return [APPLICATION_TEXT[application.role][language][partial?1:0].replace('{skill}',applicationSkillName(application.skill)).replace('{areas}',areas)];
  });
}

/** A README overview worth keeping: not just the title/heading echoed back. */
export function meaningfulDescription(description:string|undefined,repositoryName:string):string{
  const text=(description||'').replace(/^["'`\s#]+|["'`\s]+$/g,'').trim();
  const squash=(value:string)=>value.toLowerCase().replace(/[^a-z0-9]/g,'');
  const short=repositoryName.split('/').pop()||repositoryName;
  if(!text||squash(text)===squash(short)||(!/\s/.test(text)&&text.length<40))return '';
  return text;
}

/** Saved project text from before this format kept a README source line; it must be rebuilt. */
export function hasLegacySourceLine(content:string){return /^(?:Nguồn|Source): .+ · [0-9a-f]{40} · https:\/\/github\.com\//m.test(content);}
