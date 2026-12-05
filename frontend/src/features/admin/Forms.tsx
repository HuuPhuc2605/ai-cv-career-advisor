import { useState } from 'react';
import type { Catalog, Payload, Skill } from './api';

export function CatalogForm({item,clone,kind,availableSkills,disabled,onSave,onCancel}:{item?:Catalog;clone?:boolean;kind:'catalog'|'sample_jd';availableSkills:Skill[];disabled:boolean;onSave:(p:Payload)=>void;onCancel:()=>void}) {
  const [data,setData]=useState<Payload>(()=>item ? {...item.payload,requirements:item.payload.requirements.map(r=>({...r}))} : {
    careerId:'',title:'',sourceKind:kind,language:'vi',sourceUri:'',collectedAt:new Date().toISOString(),level:kind==='catalog'?'reference':'intern',
    requirements:[{description:'',relationType:'OPTIONAL'}],
  });
  function field<K extends keyof Payload>(key:K,value:Payload[K]) { setData(old=>({...old,[key]:value})); }
  return <form className="admin-editor" onSubmit={e=>{e.preventDefault();onSave(data);}}><h3>{item&&!clone?'Chỉnh sửa bản nháp':clone?'Phiên bản mới từ nguồn đã chọn':'Nguồn tham chiếu mới'}</h3>
    <div className="admin-form-grid"><label>Mã nghề hoặc nhóm JD<input required pattern="[A-Za-z0-9_-]+" maxLength={100} disabled={disabled||!!item} value={data.careerId} onChange={e=>field('careerId',e.target.value)}/></label>
    <label>Tên nguồn<input required maxLength={255} disabled={disabled} value={data.title} onChange={e=>field('title',e.target.value)}/></label>
    <label>Ngôn ngữ<select value={data.language} disabled={disabled} onChange={e=>field('language',e.target.value==='vi'?'vi':'en')}><option value="vi">Tiếng Việt</option><option value="en">English</option></select></label>
    <label>Cấp độ<select value={data.level} disabled={disabled} onChange={e=>field('level',e.target.value==='intern'?'intern':e.target.value==='fresher'?'fresher':'reference')}><option value="intern">Intern</option><option value="fresher">Fresher</option><option value="reference">Tham chiếu nghề</option></select></label>
    <label>URL nguồn HTTPS<input required type="url" pattern="https://.*" disabled={disabled} maxLength={2000} value={data.sourceUri} onChange={e=>field('sourceUri',e.target.value)} placeholder="https://…"/></label>
    <label>Ngày thu thập<input required type="date" disabled={disabled} max={new Date().toISOString().slice(0,10)} value={data.collectedAt.slice(0,10)} onChange={e=>field('collectedAt',`${e.target.value}T00:00:00Z`)}/></label></div>
    <h4>Tiêu chí và quan hệ nghề–kỹ năng</h4><p className="caption">Chọn hoặc nhập mã kỹ năng. Với danh mục nghề, backend lấy tên kỹ năng và quan hệ bắt buộc/bổ sung để dựng tiêu chí. JD mẫu giữ nguyên câu yêu cầu đã nhập.</p>
    <datalist id="admin-skill-options">{availableSkills.filter(s=>!s.disabled).map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</datalist>
    {data.requirements.map((r,i)=><fieldset key={i} disabled={disabled}><legend>Tiêu chí {i+1}</legend><label>Nội dung yêu cầu<textarea required maxLength={3000} value={r.description} onChange={e=>field('requirements',data.requirements.map((v,n)=>n===i?{...v,description:e.target.value}:v))}/></label>
      <div className="admin-form-grid"><label>Mã kỹ năng (tùy chọn)<input maxLength={100} list="admin-skill-options" value={r.skillId||''} onChange={e=>field('requirements',data.requirements.map((v,n)=>n===i?{...v,skillId:e.target.value||undefined}:v))}/></label>
      <label>Quan hệ<select value={r.relationType} onChange={e=>field('requirements',data.requirements.map((v,n)=>n===i?{...v,relationType:e.target.value==='ESSENTIAL'?'ESSENTIAL':'OPTIONAL'}:v))}><option value="ESSENTIAL">Bắt buộc</option><option value="OPTIONAL">Bổ sung</option></select></label></div>
      <button type="button" className="button plain" disabled={data.requirements.length<=1} onClick={()=>field('requirements',data.requirements.filter((_,n)=>n!==i))}>Bỏ tiêu chí {i+1}</button></fieldset>)}
    <div className="admin-actions"><button type="button" className="button secondary" disabled={disabled||data.requirements.length>=300} onClick={()=>field('requirements',[...data.requirements,{description:'',relationType:'OPTIONAL'}])}>Thêm tiêu chí</button>
    <button className="button" disabled={disabled}>Lưu nháp</button><button type="button" className="button plain" disabled={disabled} onClick={onCancel}>Đóng biểu mẫu</button></div>
  </form>;
}

export function SkillForm({item,disabled,onSave,onCancel}:{item?:Skill;disabled:boolean;onSave:(p:{name:string;category:string;description:string;disabled:boolean})=>void;onCancel:()=>void}) {
  const [name,setName]=useState(item?.name||''),[category,setCategory]=useState(item?.category||''),[description,setDescription]=useState(item?.description||''),[inactive,setInactive]=useState(item?.disabled||false);
  return <form className="admin-editor" onSubmit={e=>{e.preventDefault();onSave({name,category,description,disabled:inactive});}}><h3>{item?'Chỉnh sửa kỹ năng':'Thêm kỹ năng'}</h3>
    <div className="admin-form-grid"><label>Tên kỹ năng<input required maxLength={200} disabled={disabled} value={name} onChange={e=>setName(e.target.value)}/></label><label>Nhóm kỹ năng<input maxLength={100} disabled={disabled} value={category} onChange={e=>setCategory(e.target.value)}/></label></div>
    <label>Mô tả<textarea maxLength={3000} disabled={disabled} value={description} onChange={e=>setDescription(e.target.value)}/></label>
    <label className="admin-checkbox"><input type="checkbox" checked={inactive} disabled={disabled} onChange={e=>setInactive(e.target.checked)}/> Ngừng sử dụng kỹ năng cho nguồn mới</label>
    <div className="row"><button className="button" disabled={disabled}>Lưu kỹ năng</button><button type="button" className="button plain" disabled={disabled} onClick={onCancel}>Đóng biểu mẫu</button></div></form>;
}
