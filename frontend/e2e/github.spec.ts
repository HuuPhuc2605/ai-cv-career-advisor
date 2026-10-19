import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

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
    if(path==='/api/github/status')return r.fulfill({json:{configured:true,connected:true,login:'demo',chatCount:2,installationUrl:'https://github.com/apps/cvision-demo/installations/new'}});
    if(path==='/api/github/repositories')return r.fulfill({json:{items:[{repositoryId:8,name:'synthetic/private-demo',private:true,state:'QUEUED'}],limited:false}});
    if(path==='/api/chat/contexts')return r.fulfill({json:{items:[{revisionId:'rev',filename:'CV demo',createdAt:'2026-10-17'}]}});
    if(path==='/api/github/jobs'){
      if(req.method()==='POST'){created=true;return r.fulfill({status:201,json:{id}});}
      return r.fulfill({json:{items:created&&!removed?[{id,state:job().state}]:[]}});
    }
    if(path.endsWith('/preview')){
      previewCount++; const b=req.postDataJSON();
      const payload={version:1,facts:[{id:fid,skill:'redis',level:'implementation',role:b.selections[0].role}],cv:b.segmentIds.includes('0')?[{id:'0',text:'Built a backend project'}]:[]};
      return r.fulfill({json:{payload,hash:'a'.repeat(64),json:JSON.stringify(payload)}});
    }
    if(path.endsWith('/generate')){expect(req.postDataJSON().hash).toBe('a'.repeat(64));generated=true;return r.fulfill({json:job().result});}
    if(path===`/api/github/jobs/${id}`){if(req.method()==='DELETE'){removed=true;return r.fulfill({json:{deleted:true}});}return r.fulfill({json:job()});}
    return r.fulfill({json:{items:[]}});
  });
  await page.goto('/');
  if(width<800)await page.getByRole('button',{name:'Mở menu',exact:true}).click();
  await page.getByRole('button',{name:'GitHub & CV',exact:true}).click();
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
  expect(previewCount).toBe(2);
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
