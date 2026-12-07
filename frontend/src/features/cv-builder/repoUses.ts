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

export type EvidenceLink = {path:string;route?:string;url:string};
/** What the reviewer can check in the repository: functional areas and where each skill is used. */
export type RepoEvidence = {repositoryId:number;name:string;sha:string;resources:{name:string;evidence:EvidenceLink[]}[];usages:{skill:string;evidence:EvidenceLink[]}[]};

const safePath=(value:unknown)=>typeof value==='string'&&value.length>0&&value.length<=500&&!value.includes('..')&&!/^[a-z]+:/i.test(value);
function evidenceLink(name:string,sha:string,raw:unknown):EvidenceLink|undefined{
  const item=raw&&typeof raw==='object'?raw as Record<string,unknown>:{};
  if(!safePath(item.path))return undefined;
  const path=item.path as string,route=typeof item.route==='string'&&item.route.length<=120?item.route:undefined;
  return {path,...(route?{route}:{}),url:`https://github.com/${name}/blob/${sha}/${path.split('/').map(encodeURIComponent).join('/')}`};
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
      if(typeof entry.name!=='string'||!/^[a-z][a-z0-9 ]{1,30}$/.test(entry.name))return [];
      const evidence=(Array.isArray(entry.evidence)?entry.evidence:[]).slice(0,3).flatMap(e=>evidenceLink(name,sha,e)??[]);
      return evidence.length?[{name:entry.name,evidence}]:[];
    });
    const usages=(Array.isArray(repo.findings)?repo.findings:[]).flatMap(item=>{
      const finding=item&&typeof item==='object'?item as Record<string,unknown>:{};
      if(typeof finding.skill!=='string')return [];
      const places=Array.isArray(finding.locations)&&finding.locations.length?finding.locations:[{path:finding.path}];
      const evidence=places.slice(0,5).flatMap(e=>evidenceLink(name,sha,e)??[]);
      return evidence.length?[{skill:finding.skill,evidence}]:[];
    });
    return [{repositoryId,name,sha,resources,usages}];
  });
}
