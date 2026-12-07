import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

for(const width of [1440,390])for(const theme of ['light','dark'])test(`builder create review approve PDF ${width} ${theme}`,async({page})=>{
  test.setTimeout(60_000);
  await page.setViewportSize({width,height:950});
  await page.addInitScript(t=>localStorage.setItem('cviva-theme',t),theme);
  const gid='11111111-1111-4111-8111-111111111111',fid='22222222-2222-4222-8222-222222222222';
  let id='',version=1,approved:string|null=null,profile={},sections:unknown[]=[],selections:unknown[]=[],jobs:unknown[]=[];
  let deleted=false,generateCount=0,finishingGeneration=false,previewColor='',previewName='',previewSections='';const exportIds:string[]=[];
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
    if(path.endsWith('/pdf-preview')){previewColor=req.postDataJSON().profile.accentColor;previewName=req.postDataJSON().profile.name;previewSections=JSON.stringify(req.postDataJSON().sections);return r.fulfill({contentType:'application/pdf',body:Buffer.from('%PDF-1.4\nsynthetic preview')});}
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
  await expect(page.getByRole('heading',{name:'Repo và CV đầu vào',exact:true}).first()).toBeVisible();
  await page.getByRole('combobox',{name:/^Lượt GitHub/}).selectOption(gid);
  await page.getByRole('button',{name:'Tạo hồ sơ từ bằng chứng'}).click();
  await expect(page.getByText('Chưa có CV để đối chiếu')).toBeVisible();
  await expect(page.getByRole('heading',{name:'demo/project',exact:true})).toBeVisible();
  await expect(page.getByText('main.ts',{exact:true})).toBeVisible();
  await page.getByRole('checkbox',{name:/typescript/}).check();
  await page.getByLabel('Vai trò typescript').selectOption('partial');
  await expect(page.getByRole('textbox',{name:'Nội dung',exact:true}).first()).toHaveValue('typescript');
  const project=page.getByRole('textbox',{name:'Mô tả dự án',exact:true});
  await expect(project).toHaveValue(/demo\/project\n/);
  await expect(project).toHaveValue(/course planning web application with timetable and assignment tracking/);
  await expect(page.getByRole('link',{name:/Mở demo\/project tại README đã đọc/})).toHaveAttribute('href',`https://github.com/demo/project/blob/${'a'.repeat(40)}/README.md`);
  await expect(project).toHaveValue(/Ngôn ngữ: typescript/);
  await expect(project).toHaveValue(/GitHub: https:\/\/github.com\/demo\/project/);
  await expect(project).not.toHaveValue(/Hãy bổ sung/);
  await page.getByLabel('Họ tên *',{exact:true}).fill('Nguyễn An');
  await page.getByLabel('Email',{exact:true}).fill('an@example.invalid');
  await page.getByLabel('Vị trí mục tiêu *',{exact:true}).fill('Frontend Intern');
  await page.getByLabel('Học vấn (tùy chọn)',{exact:true}).fill('Đại học Công nghệ');
  // Step 2 shows the live preview beside the form before anything is saved.
  const livePreview=page.getByTitle('Xem trước CV theo nội dung đang chỉnh sửa');
  await expect(livePreview).toBeVisible();
  await expect.poll(()=>previewName).toBe('Nguyễn An');
  await page.getByRole('button',{name:'Lưu thông tin',exact:true}).click();
  // Step 3: design, provider consent, generation, approval and export.
  await expect(page.getByRole('heading',{name:/Màu sắc hồ sơ/})).toBeVisible();
  await page.getByRole('radio',{name:'Xanh ngọc',exact:true}).check();
  await page.getByLabel('Thông tin dưới vị trí ứng tuyển',{exact:true}).fill('Kỹ thuật phần mềm · Năm cuối');
  const image=await page.evaluate(()=>{const canvas=document.createElement('canvas');canvas.width=32;canvas.height=32;const context=canvas.getContext('2d')!;context.fillStyle='#aabbcc';context.fillRect(0,0,32,32);return canvas.toDataURL('image/png').split(',')[1];});
  await page.getByLabel('Ảnh đại diện (tùy chọn)').setInputFiles({name:'synthetic.png',mimeType:'image/png',buffer:Buffer.from(image,'base64')});
  await expect(page.getByRole('img',{name:'Ảnh đại diện trong CV'})).toBeVisible();
  await page.locator('.cv-appearance').screenshot({path:resolve('..','.local','cv-builder',`appearance-${width}-${theme}.png`)});
  await expect(livePreview).toBeVisible();
  await expect.poll(()=>previewColor).toBe('#13745B');
  await page.getByRole('radio',{name:'Tím trầm',exact:true}).check();
  await expect.poll(()=>previewColor).toBe('#614491');
  await page.getByRole('button',{name:'Ẩn xem trước',exact:true}).click();
  await expect(livePreview).toBeHidden();
  await page.getByRole('button',{name:'Hiện xem trước CV',exact:true}).click();
  await expect(livePreview).toBeVisible();
  await page.getByRole('button',{name:'Lưu CV và thiết kế',exact:true}).click();
  await expect(page.getByRole('radio',{name:'Tím trầm',exact:true})).toBeChecked();
  await expect(page.getByRole('heading',{name:'Duyệt dữ liệu gửi Google Gemini',exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Biên soạn CV',exact:true})).toBeDisabled();
  await page.getByLabel('Tôi đồng ý gửi đúng dữ liệu trên').check();
  await page.getByRole('button',{name:'Biên soạn CV',exact:true}).click();
  // A terminal failure does not discard unchanged provider preview and consent.
  await expect.poll(()=>generateCount).toBe(1);
  await expect(page.getByText(/Biên soạn CV · Có lỗi/)).toBeVisible();
  await expect(page.getByRole('button',{name:'Biên soạn CV',exact:true})).toBeEnabled();
  await page.getByRole('button',{name:'Biên soạn CV',exact:true}).click();
  await expect.poll(()=>generateCount).toBe(2);
  await expect(page.getByText(/Biên soạn CV · Hoàn tất/)).toBeVisible();
  await expect.poll(()=>previewSections).toContain('Đại học Công nghệ');
  // A failed design save keeps the change unsaved and retries with the same request id.
  await page.getByRole('radio',{name:'Xanh lam',exact:true}).check();
  await expect(page.getByRole('button',{name:'Lưu thay đổi trước khi duyệt',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Lưu CV và thiết kế',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('Synthetic save unavailable');
  expect(approveCount).toBe(0);
  await page.getByRole('button',{name:'Lưu thay đổi trước khi duyệt',exact:true}).click();
  await expect(page.getByRole('button',{name:'Lưu thay đổi trước khi duyệt',exact:true})).toBeHidden();
  await expect(livePreview).toBeVisible();
  expect(approveCount).toBe(0);
  // Export approves the saved version first; a failed export can be retried with a new request.
  await page.getByRole('button',{name:'Lưu và tạo PDF A4',exact:true}).click();
  await expect.poll(()=>approveCount).toBe(1);
  await expect(page.getByText(/Xuất PDF · Có lỗi/)).toBeVisible();
  await page.getByRole('button',{name:'Lưu và tạo PDF A4',exact:true}).click();
  await expect.poll(()=>exportIds.length).toBe(2);
  expect(exportIds[0]).not.toBe(exportIds[1]);
  const event=page.waitForEvent('download');
  await page.getByRole('button',{name:'Tải PDF',exact:true}).click();
  expect((await event).suggestedFilename()).toBe('Nguyễn An - Frontend Intern.pdf');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
  await page.screenshot({path:resolve('..','.local','cv-builder',`builder-${width}-${theme}.png`),fullPage:true});
  await page.getByText('Xóa hồ sơ này',{exact:true}).click();
  page.once('dialog',dialog=>dialog.accept());
  await page.getByRole('button',{name:'Xác nhận xóa hồ sơ và PDF'}).click();
  await expect(page.getByRole('status').filter({hasText:'PDF đang được dọn'})).toBeVisible();
});
