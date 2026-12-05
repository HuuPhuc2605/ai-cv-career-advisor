import type { Section } from './api';

const githubRepo=/https?:\/\/(?:www\.)?github\.com\/([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+)(?=[/?#\s]|$)/gi;

export function isCvProjectSection(section:Section):boolean{
  return section.id==='profile-projects'||
    section.id.startsWith('profile-project-')||
    section.id.startsWith('preserved-profile-project-')||
    section.id==='preserved-user-projects'||
    section.citations.includes('user:projects');
}

export function cvProjectRepoKeys(sections:Section[]):Set<string>{
  const keys=new Set<string>();
  for(const section of sections){
    if(section.id.startsWith('repo-project-')||!isCvProjectSection(section))continue;
    for(const match of section.content.matchAll(githubRepo))keys.add(`${match[1]}/${match[2]}`.toLowerCase());
  }
  return keys;
}

export function repositoryKey(name:string,url?:string):string|undefined{
  if(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(name))return name.toLowerCase();
  const match=url?.match(/github\.com\/([A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+)/i);
  return match?.[1].toLowerCase();
}
