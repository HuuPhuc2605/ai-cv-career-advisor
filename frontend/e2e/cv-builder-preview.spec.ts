import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

for(const width of [1440,390])for(const theme of ['light','dark'])test(`builder live preview split ${width} ${theme}`,async({page})=>{
  test.setTimeout(60_000);
  await page.setViewportSize({width,height:950});
  await page.addInitScript(t=>localStorage.setItem('cviva-theme',t),theme);
  const gid='11111111-1111-4111-8111-111111111111',fid='22222222-2222-4222-8222-222222222222';
  let id='',version=1,approved:string|null=null,profile={},sections:unknown[]=[],selections:unknown[]=[],jobs:unknown[]=[];
  let deleted=false,generateCount=0,finishingGeneration=false,previewColor='',previewName='';const exportIds:string[]=[];
  let failDesignSave=true,designSaveRequest='',approveCount=0;
  const current=()=>({id,version,github_job_id:gid,profile,sections,selections,approved_revision:approved,jobs,
    comparison:[{id:fid,skill:'typescript',level:'technology',coverage:'not_applicable',reason:'Đối chiếu tên kỹ năng',cvSources:[],repositoryId:8,sha:'a'.repeat(40)}]});
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'owner',email:'demo@example.invalid',fullName:'Demo'}}}));
  await page.route('**/api/**',async r=>{
    const req=r.request(),path=new URL(req.url()).pathname,method=req.method();
    if(path==='/api/cv-builder/bootstrap')return r.fulfill({json:{cvs:{items:[{revisionId:'rev',filename:'CV'}]},jobs:{items:[{id:gid,state:'REVIEW'}]},drafts:{items:id&&!deleted?[{id,name:'Synthetic'}]:[]}}});
    if(path==='/api/admin/access')return r.fulfill({json:{role:'user',blocked:false}});
    if(path==='/api/github/status')return r.fulfill({json:{configured:true,connected:true}});
    if(path==='/api/github/repositories')return r.fulfill({json:{items:[{repositoryId:8,name:'demo/project'}]}});
    if(path==='/api/github/jobs')return r.fulfill({json:{items:[{id:gid,state:'REVIEW'}]}});
    if(path===`/api/github/jobs/${gid}/status`)return r.fulfill({json:{id:gid,state:'REVIEW',repos:[{repositoryId:8,state:'COMPLETED'}]}});
    if(path===`/api/github/jobs/${gid}`)return r.fulfill({json:{state:'REVIEW',repos:[{repositoryId:8,name:'demo/project',project:{description:'A course planning web application with timetable and assignment tracking.',path:'README.md',sha:'a'.repeat(40),url:`https://github.com/demo/project/blob/${'a'.repeat(40)}/README.md`},findings:[{id:fid,path:'src/main.ts',references:[{commit:'a'.repeat(40)}]}]}]}});
    if(path==='/api/chat/contexts')return r.fulfill({json:{items:[{revisionId:'rev',filename:'CV đã xác nhận'}]}});
    if(path==='/api/cv-builder/drafts'){
      if(method==='POST'){id=req.postDataJSON().id;expect(req.postDataJSON().cvRevisionId).toBeUndefined();return r.fulfill({status:201,json:{id}});}
      return r.fulfill({json:{items:id&&!deleted?[{id,name:'Nguyễn An'}]:[]}});
    }
    if(path===`/api/cv-builder/drafts/${id}`){
      if(method==='GET'&&finishingGeneration){await new Promise(resolve=>setTimeout(resolve,150));finishingGeneration=false;}
      if(method==='PUT'){const b=req.postDataJSON();expect(b.expectedVersion).toBe(version);
        if(generateCount===2&&b.profile.accentColor==='#094CB2'){
          if(failDesignSave){failDesignSave=false;designSaveRequest=b.requestId;return r.fulfill({status:503,json:{detail:'Synthetic save unavailable'}});}
          expect(b.requestId).toBe(designSaveRequest);
        }
        profile=b.profile;sections=b.sections;selections=b.selections;version++;approved=null;}
      if(method==='DELETE'){deleted=true;return r.fulfill({status:202,json:{deletionPending:true}});}
      return r.fulfill({json:current()});
    }
    if(path.endsWith('/pdf-preview')){previewColor=req.postDataJSON().profile.accentColor;previewName=req.postDataJSON().profile.name;return r.fulfill({contentType:'application/pdf',body:Buffer.from('%PDF-1.4\nsynthetic preview')});}
    if(path.endsWith('/preview'))return r.fulfill({json:{hash:'a'.repeat(64),payload:{profile,facts:[{id:`github:${fid}`,skill:'typescript',role:'partial'}]}}});
    if(path.endsWith('/generate')){
      generateCount++;expect(req.postDataJSON().hash).toBe('a'.repeat(64));
      if(generateCount===1){jobs=[{id:req.postDataJSON().requestId,kind:'generate',state:'FAILED',input_version:version}];return r.fulfill({status:202,json:{id:'generate'}});}
      jobs=[{id:req.postDataJSON().requestId,kind:'generate',state:'RUNNING',input_version:version}];return r.fulfill({status:202,json:{id:'generate'}});
    }
    if(path.startsWith('/api/cv-builder/jobs/')&&path.endsWith('/status')){
      sections=[{id:'education',title:'Học vấn',content:'Đại học Công nghệ',citations:['user:education']},{id:'skills',title:'Skills',content:'typescript',citations:['github:'+fid]}];
      const inputVersion=version;version++;finishingGeneration=true;
      jobs=[{id:path.split('/').at(-2),kind:'generate',state:'COMPLETED',input_version:inputVersion}];
      return r.fulfill({json:jobs[0]});
    }
    if(path.endsWith('/approve')){approveCount++;expect(req.postDataJSON().expectedVersion).toBe(version);approved='approved-revision';return r.fulfill({json:current()});}
    if(path.endsWith('/export')){const jid=req.postDataJSON().requestId;exportIds.push(jid);jobs=[{id:jid,kind:'export',state:exportIds.length===1?'FAILED':'COMPLETED',input_version:version}];return r.fulfill({status:202,json:{id:jid}});}
    if(path.endsWith('/pdf'))return r.fulfill({contentType:'application/pdf',body:Buffer.from('%PDF-1.4\nsynthetic fixture')});
    return r.fulfill({json:{items:[]}});
  });
  await page.goto('/');
  if(width<800)await page.getByRole('button',{name:'Mở menu',exact:true}).click();
  await page.getByRole('button',{name:'GitHub, CV & Tạo PDF',exact:true}).click();
  await page.getByRole('combobox',{name:/^Lượt GitHub/}).selectOption(gid);
  await page.getByRole('button',{name:'Tạo hồ sơ từ bằng chứng'}).click();
  const frame=page.getByTitle('Xem trước CV theo nội dung đang chỉnh sửa');
  // Step 2: preview is open by default and waits for the required header fields.
  await expect(page.getByText('Nhập họ tên và vị trí mục tiêu để xem trước.')).toBeVisible();
  await page.getByLabel('Họ tên *',{exact:true}).fill('Nguyễn An');
  await page.getByLabel('Vị trí mục tiêu *',{exact:true}).fill('Frontend Intern');
  await expect(frame).toBeVisible();
  await expect.poll(()=>previewName).toBe('Nguyễn An');
  await page.getByLabel('Họ tên *',{exact:true}).fill('Nguyễn Bình');
  await expect.poll(()=>previewName).toBe('Nguyễn Bình');
  await expect(page.getByText(/chưa qua Gemini/)).toBeVisible();
  const box=await page.locator('.cv-split-preview').boundingBox(),main=await page.locator('.cv-split-main').first().boundingBox();
  if(width>=1280)expect(box!.x).toBeGreaterThan(main!.x+main!.width-1);
  else expect(box!.y).toBeGreaterThan(main!.y);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true);
  await page.screenshot({path:test.info().outputPath(`step2-${width}-${theme}.png`)});
  if(width>=1280){
    await page.mouse.wheel(0,1500);
    await expect(frame).toBeInViewport();
  }
  await page.getByRole('button',{name:'Ẩn xem trước',exact:true}).click();
  await expect(frame).toBeHidden();
  await page.getByRole('button',{name:'Hiện xem trước CV',exact:true}).click();
  await expect(frame).toBeVisible();
  // Step 3 keeps the same right-hand preview next to design and export controls.
  await page.getByRole('button',{name:'Lưu thông tin',exact:true}).click();
  await expect(page.getByRole('heading',{name:/Màu sắc hồ sơ/})).toBeVisible();
  await expect(frame).toBeVisible();
  await page.getByRole('radio',{name:'Tím trầm',exact:true}).check();
  await expect.poll(()=>previewColor).toBe('#614491');
  await page.screenshot({path:test.info().outputPath(`step3-${width}-${theme}.png`)});
});
