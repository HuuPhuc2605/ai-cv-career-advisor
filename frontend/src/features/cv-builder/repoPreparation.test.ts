import { test } from 'node:test';
import assert from 'node:assert/strict';
import { RepoPreparation } from './repoPreparation.ts';

test('background and click share one in-flight creation, including reordered selections',async()=>{
  let resolve!:()=>void;const calls:string[]=[];
  const preparation=new RepoPreparation(async id=>{calls.push(id);await new Promise<void>(r=>{resolve=r;});});
  const background=preparation.start([8,9]),click=preparation.start([9,8]);
  assert.equal(calls.length,1);resolve();
  assert.equal(await background,await click);
  assert.equal(await preparation.start([8,9]),await click);
  assert.equal(calls.length,1);
});

test('network retry preserves id and a changed selection cannot reuse another result',async()=>{
  const calls:{id:string;ids:number[]}[]=[];
  const preparation=new RepoPreparation(async(id,ids)=>{calls.push({id,ids});if(calls.length===1)throw Error('timeout');});
  await assert.rejects(preparation.start([8]));await preparation.start([8]);await preparation.start([9]);
  assert.equal(calls[0].id,calls[1].id);assert.notEqual(calls[1].id,calls[2].id);
  preparation.clear();await preparation.start([9]);assert.notEqual(calls[2].id,calls[3].id);
});

test('late creation after invalidation cannot replace the new selection',async()=>{
  let resolve!:()=>void;
  const preparation=new RepoPreparation(async(_id,ids)=>{if(ids[0]===8)await new Promise<void>(r=>{resolve=r;});});
  const old=preparation.start([8]);preparation.clear();const current=await preparation.start([9]);
  resolve();assert.notEqual(await old,current);assert.equal(await preparation.start([9]),current);
});

test('deletion waits for all already submitted creations even after selection changed',async()=>{
  let resolve!:()=>void,settled=false;
  const preparation=new RepoPreparation(async(_id,ids)=>{if(ids[0]===8)await new Promise<void>(r=>{resolve=r;});});
  const first=preparation.start([8]);await preparation.start([9]);preparation.clear();
  const barrier=preparation.settle().then(()=>{settled=true;});
  await Promise.resolve();assert.equal(settled,false);resolve();await first;await barrier;assert.equal(settled,true);
});

test('job creation uses the source key from the start call, not a later mutable selection',async()=>{
  const sources:string[]=[];
  const preparation=new RepoPreparation(async(_id,_ids,source)=>{sources.push(source);});
  await preparation.start([8],'cv-before');
  await preparation.start([9],'cv-after');
  assert.deepEqual(sources,['cv-before','cv-after']);
});
