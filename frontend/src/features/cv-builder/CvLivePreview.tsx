import { useEffect, useState } from 'react';
import { EyeOff, RefreshCw } from 'lucide-react';
import { previewPdf } from './api';
import type { Choice, Profile, Section } from './api';

const DEBOUNCE_MS=900;

/** Live A4 preview rendered by the same server renderer as the exported PDF.
 * Unsaved content is sent only to the owner-bound pdf-preview endpoint; nothing is stored. */
export function CvLivePreview({draftId,version,profile,sections,selections,workflowId='',note,onHide}:{
  draftId:string;version:number;profile:Profile;sections:Section[];selections:Choice[];workflowId?:string;note:string;onHide:()=>void;
}){
  const [url,setUrl]=useState<string>(),[loading,setLoading]=useState(false),[error,setError]=useState(''),[updatedAt,setUpdatedAt]=useState<Date>(),[attempt,setAttempt]=useState(0);
  const ready=Boolean(profile.name.trim()&&profile.targetRole.trim());
  const input=JSON.stringify({expectedVersion:version,profile,sections,selections});
  useEffect(()=>{
    setError('');
    if(!ready){setLoading(false);return;}
    setLoading(true);
    let active=true;
    const timer=window.setTimeout(()=>{
      void previewPdf(draftId,{expectedVersion:version,profile,sections,selections},workflowId).then(blob=>{
        if(!active)return;
        const next=URL.createObjectURL(blob);
        // Keep the previous page visible until the new one is ready, then release it.
        setUrl(old=>{if(old)URL.revokeObjectURL(old);return next;});
        setUpdatedAt(new Date());
      }).catch(e=>{if(active)setError(e instanceof Error?e.message:'Chưa thể dựng bản xem trước.');})
        .finally(()=>{if(active)setLoading(false);});
    },DEBOUNCE_MS);
    return()=>{active=false;clearTimeout(timer);};
    // input already encodes profile/sections/selections/version.
  },[draftId,input,workflowId,ready,attempt]);
  useEffect(()=>()=>{setUrl(old=>{if(old)URL.revokeObjectURL(old);return undefined;});},[]);
  const status=!ready?'Chờ họ tên và vị trí mục tiêu':loading?'Đang cập nhật…':updatedAt?`Đã cập nhật lúc ${updatedAt.toLocaleTimeString('vi-VN')}`:'';
  return <div className="cv-split-preview-inner">
    <div className="cv-split-preview-heading">
      <div><span className="cv-section-kicker">XEM TRƯỚC TRỰC TIẾP</span><strong>CV theo nội dung đang chỉnh sửa</strong><small role="status" aria-live="polite">{status}</small></div>
      <button className="link-button" type="button" onClick={onHide}><EyeOff size={16} aria-hidden="true"/> Ẩn xem trước</button>
    </div>
    <p className="caption">{note}</p>
    {error&&<p role="alert" className="match-error">{error} <button className="link-button" type="button" onClick={()=>setAttempt(value=>value+1)}><RefreshCw size={14} aria-hidden="true"/> Thử lại</button></p>}
    {!ready&&<div className="cv-preview-loading">Nhập họ tên và vị trí mục tiêu để xem trước.</div>}
    {ready&&url&&<iframe title="Xem trước CV theo nội dung đang chỉnh sửa" src={url}/>}
    {ready&&!url&&<div className="cv-preview-loading" aria-hidden="true">{error?'Chưa có bản xem trước.':'Đang dựng trang A4…'}</div>}
  </div>;
}
