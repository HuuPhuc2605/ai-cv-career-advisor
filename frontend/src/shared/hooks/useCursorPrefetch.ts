import { useCallback, useEffect, useRef, useState } from 'react';

export type CursorPage<T> = { items:T[]; nextCursor?:string; limited:boolean };

/** Keep the first page visible and warm later pages in the background. */
export function useCursorPrefetch<T>(load:(cursor?:string)=>Promise<CursorPage<T>>, keyOf:(item:T)=>string|number, maxItems=Number.POSITIVE_INFINITY){
  const [items,setItems]=useState<T[]>([]),[readyCount,setReadyCount]=useState(0);
  const [cursor,setCursor]=useState<string|undefined>(undefined),[loading,setLoading]=useState(false);
  const [limited,setLimited]=useState(false),[error,setError]=useState('');
  const queue=useRef<CursorPage<T>[]>([]),generation=useRef(0),nextCursor=useRef<string|undefined>(undefined),loadedCount=useRef(0);

  const prefetch=useCallback(async(start:string,token:number)=>{
    let current:string|undefined=start;
    setLoading(true);setError('');
    try{
      while(current&&token===generation.current&&loadedCount.current<maxItems){
        const page=await load(current);
        if(token!==generation.current)return;
        if(page.items.length===0){current=undefined;nextCursor.current=undefined;setCursor(undefined);break;}
        const remaining=maxItems-loadedCount.current;
        const bounded=Number.isFinite(remaining)?{...page,items:page.items.slice(0,remaining)}:page;
        queue.current.push(bounded);loadedCount.current+=bounded.items.length;setReadyCount(queue.current.length);
        setLimited(old=>old||page.limited);
        current=page.nextCursor;nextCursor.current=current;setCursor(current);
      }
    }catch(reason){
      if(token===generation.current){nextCursor.current=current;setCursor(current);setError(reason instanceof Error?reason.message:'Không thể tải thêm dữ liệu.');}
    }finally{
      if(token===generation.current)setLoading(false);
    }
  },[load,maxItems]);

  const reset=useCallback((first:CursorPage<T>)=>{
    const token=++generation.current;
    queue.current=[];nextCursor.current=first.nextCursor;loadedCount.current=first.items.length;
    setItems(first.items);setReadyCount(0);setCursor(first.nextCursor);setLimited(first.limited);
    setError('');setLoading(false);
    if(first.nextCursor)void prefetch(first.nextCursor,token);
  },[prefetch]);

  const append=useCallback((values:T[])=>setItems(old=>{
      const seen=new Set(old.map(keyOf));
      return [...old,...values.filter(item=>{const key=keyOf(item);if(seen.has(key))return false;seen.add(key);return true;})];
    }),[keyOf]);

  const revealNext=useCallback(async()=>{
    const queued=queue.current.shift();
    if(queued){append(queued.items);setReadyCount(queue.current.length);return true;}
    const current=nextCursor.current;
    if(!current||loading)return false;
    const token=generation.current;setLoading(true);setError('');
    try{
      const page=await load(current);
      if(token!==generation.current)return false;
      nextCursor.current=page.nextCursor;setCursor(page.nextCursor);setLimited(old=>old||page.limited);
      loadedCount.current+=page.items.length;append(page.items);return page.items.length>0;
    }catch(reason){
      if(token===generation.current)setError(reason instanceof Error?reason.message:'Không thể tải thêm dữ liệu.');
      return false;
    }finally{if(token===generation.current)setLoading(false);}
  },[append,load,loading]);

  const retry=useCallback(()=>{
    const current=nextCursor.current;
    if(current&&!loading){
      if(loadedCount.current>=maxItems)void revealNext();
      else void prefetch(current,generation.current);
    }
  },[loading,maxItems,prefetch,revealNext]);

  useEffect(()=>()=>{generation.current++;},[]);
  return {items,readyCount,cursor,loading,limited,error,moreAvailable:readyCount>0||loading||!!cursor,
    revealNext,retry,reset};
}
