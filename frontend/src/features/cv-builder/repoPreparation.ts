type Entry = { key:string; id:string; promise?:Promise<string>; created:boolean };

/** One current selection, scoped to the mounted account panel. No evidence cache. */
export class RepoPreparation {
  private entry?:Entry;
  private pending=new Set<Promise<string>>();
  private create:(id:string, ids:number[], sourceKey:string)=>Promise<unknown>;
  constructor(create:(id:string, ids:number[], sourceKey:string)=>Promise<unknown>){this.create=create;}
  clear(){this.entry=undefined;}
  async settle(){await Promise.allSettled([...this.pending]);}
  start(ids:number[],sourceKey=''):Promise<string>{
    const sorted=[...ids].sort((a,b)=>a-b),key=JSON.stringify([sourceKey,sorted]);
    if(!sorted.length||sorted.length>3)return Promise.reject(new Error('Chọn từ 1 đến 3 repo.'));
    if(this.entry?.key!==key)this.entry={key,id:crypto.randomUUID(),created:false};
    const entry=this.entry;
    if(entry.created)return Promise.resolve(entry.id);
    if(!entry.promise){
      entry.promise=this.create(entry.id,sorted,sourceKey).then(()=>{entry.created=true;return entry.id;})
        .finally(()=>{this.pending.delete(promise);entry.promise=undefined;});
      const promise=entry.promise;
      this.pending.add(promise);
    }
    return entry.promise;
  }
}
