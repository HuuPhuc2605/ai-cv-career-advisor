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
