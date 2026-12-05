import { useEffect, useRef, useState } from 'react';
import type { CSSProperties } from 'react';
import { Camera, Check, Eye, Palette, X } from 'lucide-react';
import { previewPdf } from './api';
import type { Choice, Profile, Section } from './api';
import './appearance.css';

const colors=[['#094CB2','Xanh lam'],['#13745B','Xanh ngọc'],['#614491','Tím trầm'],['#A03E48','Đỏ rượu'],['#925C18','Nâu đồng'],['#374151','Xám than']] as const;

async function portrait(file:File):Promise<string>{
  if(!['image/jpeg','image/png'].includes(file.type)||file.size>5*1024*1024)throw new Error('Chọn ảnh PNG/JPEG tối đa 5 MB.');
  const bitmap=await createImageBitmap(file);
  try{
    const canvas=document.createElement('canvas');canvas.width=160;canvas.height=160;
    const context=canvas.getContext('2d');if(!context)throw new Error('Trình duyệt không hỗ trợ xử lý ảnh.');
    const size=Math.min(bitmap.width,bitmap.height);
    context.fillStyle='#ffffff';context.fillRect(0,0,160,160);
    context.drawImage(bitmap,(bitmap.width-size)/2,(bitmap.height-size)/2,size,size,0,0,160,160);
    const result=canvas.toDataURL('image/jpeg',.72);
    if(result.length>32000)throw new Error('Ảnh quá phức tạp; hãy chọn ảnh nền đơn giản hơn.');
    return result;
  }finally{bitmap.close();}
}

export function CvAppearance({draftId,version,profile,sections,selections,workflowId='',disabled,dirty,onSave,onChange,onLanguageChange}:{
  draftId:string;version:number;profile:Profile;sections:Section[];selections:Choice[];workflowId?:string;disabled:boolean;dirty:boolean;onSave:()=>void;onChange:(patch:Partial<Profile>)=>void;onLanguageChange:(language:Profile['language'])=>void;
}){
  const alive=useRef(true);
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
  const [open,setOpen]=useState(false),[url,setUrl]=useState<string>(),[loading,setLoading]=useState(false),[error,setError]=useState('');
  const input=JSON.stringify({expectedVersion:version,profile,sections,selections});
  useEffect(()=>{
    setUrl(undefined);setError('');setLoading(open);
    if(!open)return;
    let active=true,ownedUrl:string|undefined;
    const timer=window.setTimeout(()=>{
      void previewPdf(draftId,{expectedVersion:version,profile,sections,selections},workflowId).then(blob=>{
        if(!active)return;
        ownedUrl=URL.createObjectURL(blob);setUrl(ownedUrl);
      }).catch(e=>{if(active)setError(e instanceof Error?e.message:'Chưa thể dựng bản xem trước.');})
        .finally(()=>{if(active)setLoading(false);});
    },500);
    return()=>{active=false;clearTimeout(timer);if(ownedUrl)URL.revokeObjectURL(ownedUrl);};
  },[draftId,input,open,workflowId]);
  return <section className="panel cv-appearance" aria-labelledby="cv-appearance-title">
    <header><div><span className="eyebrow">THIẾT KẾ HỒ SƠ</span><h2 id="cv-appearance-title"><Palette size={22} aria-hidden="true"/> Màu sắc & xem trước</h2><p>Một màu chủ đạo cho tên, tiêu đề, icon, đường kẻ và nền nhạt của CV.</p></div>
      <button className="button secondary" disabled={disabled||!profile.name.trim()||!profile.targetRole.trim()} aria-expanded={open} onClick={()=>setOpen(v=>!v)}><Eye size={18} aria-hidden="true"/>{open?'Đóng xem trước':'Xem trước thiết kế'}</button>
    </header>
    <fieldset disabled={disabled} className="cv-design-controls"><legend>Màu chủ đạo của CV</legend>
      <div className="cv-color-options" role="radiogroup" aria-label="Bảng màu CV">{colors.map(([color,name])=><label key={color} className="cv-color-option" style={{'--cv-swatch':color} as CSSProperties}>
        <input type="radio" name="cv-accent" value={color} checked={profile.accentColor.toLowerCase()===color.toLowerCase()} onChange={()=>onChange({accentColor:color})}/><span className="cv-color-dot">{profile.accentColor.toLowerCase()===color.toLowerCase()&&<Check size={18} aria-hidden="true"/>}</span><span>{name}</span>
      </label>)}</div>
      <label className="cv-custom-color">Màu tùy chọn<input type="color" value={profile.accentColor} onChange={event=>onChange({accentColor:event.target.value})}/><output>{profile.accentColor.toUpperCase()}</output></label>
      <p className="caption">Màu quá sáng được điều chỉnh đậm hơn ở chữ và icon để dễ đọc. Lưu thay đổi và duyệt lại trước khi xuất PDF.</p>
    </fieldset>
    <fieldset disabled={disabled} className="cv-design-controls"><legend>Ảnh & dòng thông tin đầu CV</legend>
      <div className="cv-portrait-control">{profile.photoData?<img src={profile.photoData} alt="Ảnh đại diện trong CV"/>:<div className="cv-portrait-placeholder"><Camera size={28} aria-hidden="true"/></div>}
        <label>Ảnh đại diện (tùy chọn)<input type="file" accept="image/png,image/jpeg" onChange={event=>{const file=event.target.files?.[0];event.target.value='';if(file)void portrait(file).then(photoData=>{if(alive.current)onChange({photoData});}).catch(e=>{if(alive.current)setError(e instanceof Error?e.message:'Ảnh không hợp lệ.');});}}/><small>PNG/JPEG tối đa 5 MB; ảnh được cắt vuông để vừa khung tròn.</small></label>
        {profile.photoData&&<button className="link-button" onClick={()=>onChange({photoData:''})}><X size={16} aria-hidden="true"/> Bỏ ảnh</button>}
      </div>
      <label>Thông tin dưới vị trí ứng tuyển<input maxLength={200} value={profile.headlineDetails} placeholder="Ví dụ: Kỹ thuật phần mềm · Trường · Năm học" onChange={e=>onChange({headlineDetails:e.target.value})}/></label>
    </fieldset>
    <fieldset disabled={disabled} className="cv-design-controls"><legend>Ngôn ngữ hồ sơ</legend>
      <label>Ngôn ngữ CV<select value={profile.language} onChange={e=>onLanguageChange(e.target.value==='en'?'en':'vi')}><option value="vi">Tiếng Việt</option><option value="en">English</option></select></label>
      <p className="caption">Lựa chọn này đổi tiêu đề các mục và ngôn ngữ hiển thị của hồ sơ mới. CV cũ vẫn giữ nguyên.</p>
    </fieldset>
    {open&&<div className="cv-live-preview"><div className="cv-preview-status"><span>Bản xem trước · nội dung đang chỉnh sửa</span><span role="status">{loading?'Đang cập nhật…':url?'Đã cập nhật':''}</span></div>
      {error&&<p role="alert" className="match-error">{error}</p>}
      {url&&<iframe title="Xem trước thiết kế CV" src={url}/>}
      {!url&&loading&&<div className="cv-preview-loading" aria-hidden="true">Đang dựng trang A4…</div>}
      <p className="caption">Bản xem trước dùng cùng mẫu với PDF xuất. Thay đổi chưa lưu không thay thế CV đã duyệt.</p>
    </div>}
    {!open&&error&&<p role="alert" className="match-error">{error}</p>}
    <div className="github-toolbar"><button className="button primary" disabled={disabled||!dirty} onClick={onSave}>Lưu CV và thiết kế</button><span role="status">{dirty?'Có thay đổi chưa lưu · lưu để tiếp tục duyệt CV.':'Không có thay đổi chưa lưu.'}</span></div>
  </section>;
}
