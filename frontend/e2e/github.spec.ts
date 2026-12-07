import { test, expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { resolve } from 'node:path';

// The GitHub comparison panel has no menu entry; users reach it when GitHub
// redirects back after the App installation (`?code=&state=`).
async function openGithubPanel(page:Page){
  await page.goto('/?code=synthetic-only&state=synthetic-owner-bound-state');
  await expect(page).toHaveURL('http://127.0.0.1:5174/');
}

for(const width of [1440,390])for(const theme of ['light','dark'])test(`github review consent deletion ${width} ${theme}`,async({page})=>{
  await page.setViewportSize({width,height:950});
  await page.addInitScript(theme=>localStorage.setItem('cviva-theme',theme),theme);
  const id='11111111-1111-4111-8111-111111111111', fid='22222222-2222-4222-8222-222222222222';
  let created=false, generated=false, removed=false, previewCount=0;
  const job=()=>({id,state:generated?'COMPLETED':'REVIEW',usable:true,chatCount:2,omittedSegments:1,
    repos:[{repositoryId:8,name:'synthetic/private-demo',private:true,state:'COMPLETED',sha:'a'.repeat(40),scope:{files:2,limited:true},
      findings:[{id:fid,skill:'redis',level:'implementation',path:'src/cache.py',coverage:'not_seen'}]}],
    segments:[{id:'0',text:'Built a backend project'}],result:generated?{blocks:[{text:'Đóng góp triển khai cache Redis; hãy kiểm tra vai trò trước khi thêm.',citations:[`github:${fid}`]}]}:null});
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'github-owner',email:'demo@example.invalid',fullName:'Minh Anh'}}}));
  await page.route('**/api/**',r=>{
    if(new URL(r.request().url()).pathname === '/api/admin/access') return r.fulfill({json:{role:'user',blocked:false}});
    const req=r.request(),path=new URL(req.url()).pathname;
    if(path==='/api/github/callback')return r.fulfill({json:{connected:true}});
    if(path==='/api/github/status')return r.fulfill({json:{configured:true,connected:true,login:'demo',chatCount:2,installationUrl:'https://github.com/apps/cvision-demo/installations/new'}});
    if(path==='/api/github/repositories')return r.fulfill({json:{items:[{repositoryId:8,name:'synthetic/private-demo',private:true,state:'QUEUED'}],limited:false}});
    if(path==='/api/chat/contexts')return r.fulfill({json:{items:[{revisionId:'rev',filename:'CV demo',createdAt:'2026-10-17'}]}});
    if(path==='/api/github/jobs'){
      if(req.method()==='POST'){created=true;return r.fulfill({status:201,json:{id}});}
      return r.fulfill({json:{items:created&&!removed?[{id,state:job().state}]:[]}});
    }
    if(path==='/api/cv-builder/github-jobs'&&req.method()==='DELETE'){removed=true;return r.fulfill({json:{deleted:1,all:false}});}
    if(path.endsWith('/preview')){
      previewCount++; const b=req.postDataJSON();
      const payload={version:1,facts:[{id:fid,skill:'redis',level:'implementation',role:b.selections[0].role}],cv:b.segmentIds.includes('0')?[{id:'0',text:'Built a backend project'}]:[]};
      return r.fulfill({json:{payload,hash:'a'.repeat(64),json:JSON.stringify(payload)}});
    }
    if(path.endsWith('/generate')){expect(req.postDataJSON().hash).toBe('a'.repeat(64));generated=true;return r.fulfill({json:job().result});}
    if(path===`/api/github/jobs/${id}`)return r.fulfill({json:job()});
    return r.fulfill({json:{items:[]}});
  });
  await openGithubPanel(page);
  await expect(page.getByRole('heading',{name:'Đối chiếu GitHub với CV'})).toBeVisible();
  await page.getByLabel('CV đã xác nhận').selectOption('rev');
  await page.getByLabel('synthetic/private-demo · Riêng tư').check();
  await page.getByRole('button',{name:'Thu thập bằng chứng',exact:true}).click();
  await expect(page.getByText('Chưa thấy trong CV đã chọn', {exact:false})).toBeVisible();
  await page.getByRole('checkbox',{name:/redis.*Có triển khai liên quan/}).check();
  await page.getByLabel('Vai trò của bạn').selectOption('mine');
  await page.getByRole('button',{name:'Xem chính xác dữ liệu dự kiến gửi'}).click();
  const generate=page.getByRole('button',{name:'3. Tạo gợi ý từ gói đã duyệt'});
  await expect(generate).toBeDisabled();
  await page.getByText('Xem JSON chính xác',{exact:true}).click();
  await expect(page.locator('pre')).not.toContainText('src/cache.py');
  await page.getByLabel('Tôi đồng ý gửi đúng dữ liệu trên').check();
  await expect(generate).toBeEnabled();
  await page.getByLabel('Vai trò của bạn').selectOption('partial');
  await expect(generate).toHaveCount(0);
  await page.getByRole('button',{name:'Xem chính xác dữ liệu dự kiến gửi'}).click();
  await expect.poll(()=>previewCount).toBe(2);
  await page.getByLabel('Tôi đồng ý gửi đúng dữ liệu trên').check();
  await generate.click();
  await expect(page.getByRole('heading',{name:'Gợi ý để bạn kiểm tra'})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
  await page.screenshot({path:resolve('..','.local','github','screenshots',`review-${width}-${theme}.png`),fullPage:true});
  await page.getByRole('button',{name:'Xóa lượt đối chiếu',exact:true}).click();
  await expect(page.getByRole('dialog')).toContainText('toàn bộ 2 cuộc chat');
  await page.getByRole('button',{name:'Xác nhận xóa',exact:true}).click();
  await expect.poll(()=>removed).toBe(true);
});

test('github without App explains setup and callback code leaves URL immediately',async({page})=>{
  let consumed=0;
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'owner',email:'demo@example.invalid',fullName:'Demo'}}}));
  await page.route('**/api/**',r=>{
    if(new URL(r.request().url()).pathname === '/api/admin/access') return r.fulfill({json:{role:'user',blocked:false}});
    if(new URL(r.request().url()).pathname==='/api/github/callback'){consumed++;return r.fulfill({json:{connected:true}});}
    if(new URL(r.request().url()).pathname==='/api/github/status')return r.fulfill({json:{configured:false,connected:false}});
    return r.fulfill({json:{items:[]}});
  });
  await page.goto('/?code=synthetic-only&state=synthetic-owner-bound-state');
  await expect(page).toHaveURL('http://127.0.0.1:5174/');
  await expect(page.getByRole('heading',{name:'Chưa cấu hình GitHub App'})).toBeVisible();
  expect(consumed).toBe(1);
});

test('github repository list renders five first and reveals the prefetched next page',async({page})=>{
  let pageFourRequests=0;
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'github-owner',email:'demo@example.invalid',fullName:'Demo'}}}));
  await page.route('**/api/**',r=>{
    const path=new URL(r.request().url());
    if(path.pathname==='/api/admin/access')return r.fulfill({json:{role:'user',blocked:false}});
    if(path.pathname==='/api/github/callback')return r.fulfill({json:{connected:true}});
    if(path.pathname==='/api/github/status')return r.fulfill({json:{configured:true,connected:true,login:'demo'}});
    if(path.pathname==='/api/github/jobs')return r.fulfill({json:{items:[]}});
    if(path.pathname==='/api/chat/contexts')return r.fulfill({json:{items:[]}});
    if(path.pathname==='/api/github/repositories'){
      const cursor=path.searchParams.get('cursor');
      if(cursor==='page-4'){pageFourRequests++;return r.fulfill({json:{items:Array.from({length:5},(_,i)=>({repositoryId:i+16,name:`demo/repo-${i+16}`,private:false,state:'QUEUED'})),limited:false}});}
      if(cursor==='page-2'||cursor==='page-3'){
        const start=cursor==='page-2'?6:11,next=cursor==='page-2'?'page-3':'page-4';
        return r.fulfill({json:{items:Array.from({length:5},(_,i)=>({repositoryId:start+i,name:`demo/repo-${start+i}`,private:false,state:'QUEUED'})),nextCursor:next,limited:false}});
      }
      return r.fulfill({json:{items:Array.from({length:5},(_,i)=>({repositoryId:i+1,name:`demo/repo-${i+1}`,private:false,state:'QUEUED'})),nextCursor:'page-2',limited:false}});
    }
    return r.fulfill({json:{items:[]}});
  });
  await openGithubPanel(page);
  await expect(page.getByLabel(/demo\/repo-[1-5]/)).toHaveCount(5);
  const more=page.getByRole('button',{name:'Xem thêm 5 repo'});
  await expect(more).toBeVisible();
  await more.click();
  await expect(page.locator('.github-form fieldset .github-check')).toHaveCount(10);
  await page.getByRole('button',{name:'Xem thêm 5 repo'}).click();
  await expect(page.locator('.github-form fieldset .github-check')).toHaveCount(15);
  expect(pageFourRequests).toBe(0);
  await page.getByRole('button',{name:'Tải thêm 5 repo từ GitHub'}).click();
  await expect(page.locator('.github-form fieldset .github-check')).toHaveCount(20);
  expect(pageFourRequests).toBe(1);
});

test('saved GitHub runs can be deleted by selection or all at once',async({page})=>{
  const ids=['11111111-1111-4111-8111-111111111111','22222222-2222-4222-8222-222222222222'];
  let jobs=ids.map(id=>({id,state:'COMPLETED'}));const deletes:unknown[]=[];
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'owner',email:'demo@example.invalid',fullName:'Demo'}}}));
  await page.route('**/api/**',r=>{
    const req=r.request(),path=new URL(req.url()).pathname;
    if(path==='/api/admin/access')return r.fulfill({json:{role:'user',blocked:false}});
    if(path==='/api/github/callback')return r.fulfill({json:{connected:true}});
    if(path==='/api/github/status')return r.fulfill({json:{configured:true,connected:false,chatCount:0}});
    if(path==='/api/github/jobs')return r.fulfill({json:{items:jobs}});
    if(path==='/api/cv-builder/github-jobs'&&req.method()==='DELETE'){
      const body=req.postDataJSON();deletes.push(body);
      if(body?.ids)jobs=jobs.filter(job=>!body.ids.includes(job.id));else jobs=[];
      return r.fulfill({json:{deleted:body?.ids?.length??2,all:!body?.ids}});
    }
    return r.fulfill({json:{items:[]}});
  });
  await openGithubPanel(page);
  await expect(page.locator('.cv-collection-row')).toHaveCount(2);
  await page.locator('.cv-collection-row input').first().check();
  await page.getByRole('button',{name:'Xóa đã chọn (1)'}).click();
  await page.getByRole('button',{name:'Xác nhận xóa',exact:true}).click();
  await expect(page.locator('.cv-collection-row')).toHaveCount(1);
  expect(deletes[0]).toEqual({ids:[ids[0]]});
  await page.getByRole('button',{name:'Xóa tất cả lượt đã lưu',exact:true}).click();
  await page.getByRole('button',{name:'Xác nhận xóa',exact:true}).click();
  await expect(page.getByText('Chưa có lượt đối chiếu.')).toBeVisible();
  expect(deletes[1]).toBeNull();
});
