import { test, expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { resolve } from 'node:path';
const id='11111111-1111-4111-8111-111111111111';
async function fixture(page:Page) {
  const state={role:'admin',blocked:false,version:0,deny:false,timeout:false,catalogs:[] as Record<string,unknown>[],audit:[] as Record<string,unknown>[]};
  await page.route('**/auth/**',route=>route.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id,email:'admin@example.invalid',fullName:'Admin giả lập'}}}));
  await page.route('**/api/**',async route=>{
    const req=route.request(),url=new URL(req.url()),path=url.pathname;
    if(state.deny)return route.fulfill({status:403,json:{error:'Quyền vừa bị thu hồi'}});
    if(path==='/api/admin/access')return route.fulfill({json:{role:state.role,blocked:false}});
    if(state.timeout&&req.method()!=='GET')return route.fulfill({status:504,json:{error:'Timeout'}});
    if(path==='/api/admin/overview')return route.fulfill({json:{services:['user','parser','workflow','matcher','advisor'].map(service=>({service,available:true}))}});
    if(path.endsWith('/stats')) {
      if(path.includes('/parser/'))return route.fulfill({status:503,json:{error:'Unavailable'}});
      return route.fulfill({json:{accounts:3,blocked:state.blocked?1:0}});
    }
    if(path==='/api/admin/users')return route.fulfill({json:{items:[{id,email:'member@example.invalid',fullName:'Thành viên giả lập',role:'user',blocked:state.blocked,version:state.version}],total:1,page:1,limit:20}});
    if(path===`/api/admin/users/${id}`){const body=req.postDataJSON();expect(body.expectedVersion).toBe(state.version);state.blocked=body.blocked;state.version++;state.audit.push({id:String(state.version),actor_id:id,target_id:id,action:'account.update',changes:{blocked:state.blocked},created_at:'2026-10-19T00:00:00Z'});return route.fulfill({json:{version:state.version}});}
    if(path.endsWith('/audit'))return route.fulfill({json:{items:state.audit,nextCursor:null}});
    if(path==='/api/admin/skills')return route.fulfill({json:{items:[{id:'python',name:'Python',category:'IT',description:'',disabled:false,version:0}],total:1,page:1,limit:20}});
    if(path==='/api/admin/catalog'&&req.method()==='GET')return route.fulfill({json:{items:state.catalogs,total:state.catalogs.length,page:1,limit:20}});
    if(path==='/api/admin/catalog'&&req.method()==='POST'){const payload=req.postDataJSON().payload;state.catalogs.push({id:'draft-1',version:1,edit_version:1,status:'draft',payload,data:{requirements:payload.requirements}});return route.fulfill({status:201,json:state.catalogs[0]});}
    if(path.startsWith('/api/admin/catalog/draft-1/')){const item=state.catalogs[0];expect(req.postDataJSON().expectedVersion).toBe(item.edit_version);item.edit_version=Number(item.edit_version)+1;item.status=path.endsWith('/approve')?'approved':path.endsWith('/publish')?'published':'withdrawn';return route.fulfill({json:item});}
    return route.fulfill({status:404,json:{error:'Unexpected fixture request'}});
  });
  return state;
}

async function navigateAdmin(page:Page,label:string) {
  if ((page.viewportSize()?.width || 1440) <= 900) await page.getByRole('button',{name:'Mở menu quản trị',exact:true}).click();
  if ((page.viewportSize()?.width || 1440) <= 900) await expect(page.getByRole('dialog',{name:'Menu quản trị'})).toHaveCSS('transform','matrix(1, 0, 0, 1, 0, 0)');
  if ((page.viewportSize()?.width || 1440) <= 900) await page.screenshot({path:resolve('..','.local','admin-separated','mobile-menu.png'),fullPage:true});
  await page.getByRole('link',{name:label,exact:true}).click();
}

for(const width of [1440,390])for(const theme of ['light','dark']){
  test(`admin dashboard accounts and audit ${width} ${theme}`,async({page})=>{
    await page.setViewportSize({width,height:950});await page.addInitScript(theme=>localStorage.setItem('cviva-theme',theme),theme);
    await fixture(page);await page.goto('/admin');
    await expect(page.getByRole('heading',{name:'Tổng quan hệ thống',level:1})).toBeVisible();
    await expect(page.getByText('Chưa tải được thống kê',{exact:true})).toBeVisible();
    await page.screenshot({path:resolve('..','.local','admin-separated',`overview-${width}-${theme}.png`),fullPage:true});
    await expect(page.getByRole('button',{name:'Mở chat tư vấn AI'})).toHaveCount(0);
    await navigateAdmin(page,'Tài khoản');
    await page.getByRole('button',{name:'Khóa',exact:true}).click();
    await expect(page.getByRole('group',{name:'Xác nhận thao tác quản trị'})).toBeFocused();
    await page.screenshot({path:resolve('..','.local','admin-separated',`confirm-${width}-${theme}.png`),fullPage:true});
    await page.getByLabel('Lý do thao tác').fill('Kiểm tra giả lập');await page.getByRole('button',{name:'Xác nhận',exact:true}).click();
    await expect(page.getByRole('button',{name:'Mở khóa',exact:true})).toBeVisible();
    await page.screenshot({path:resolve('..','.local','admin-separated',`saved-${width}-${theme}.png`),fullPage:true});
    await navigateAdmin(page,'Nhật ký');await expect(page.getByText('account.update',{exact:true})).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
    await page.screenshot({path:resolve('..','.local','admin','screenshots',`audit-${width}-${theme}.png`),fullPage:true});
  });
}

test('admin creates draft approves publishes and withdraws a sample JD',async({page})=>{
  await fixture(page);await page.goto('/admin');await navigateAdmin(page,'JD mẫu');
  await page.getByRole('button',{name:'Tạo bản nháp',exact:true}).click();
  await page.getByLabel('Mã nghề hoặc nhóm JD').fill('backend');await page.getByLabel('Tên nguồn',{exact:true}).fill('Backend thực tập');
  await page.getByLabel('URL nguồn HTTPS').fill('https://example.invalid/jd');await page.getByLabel('Nội dung yêu cầu').fill('Python');
  await page.getByRole('button',{name:'Lưu nháp',exact:true}).click();await page.getByLabel('Lý do thao tác').fill('Nguồn giả lập');await page.getByRole('button',{name:'Xác nhận',exact:true}).click();
  for(const action of ['Duyệt','Xuất bản','Ngừng sử dụng']){await page.getByRole('button',{name:action,exact:true}).click();await page.getByLabel('Lý do thao tác').fill('Kiểm duyệt giả lập');await page.getByRole('button',{name:'Xác nhận',exact:true}).click();}
  await expect(page.getByText('Đã ngừng · v1',{exact:true})).toBeVisible();
});

test('revoked Admin clears personal admin data and mutation timeout requires reload',async({page})=>{
  const state=await fixture(page);await page.goto('/admin');await navigateAdmin(page,'Tài khoản');
  state.timeout=true;await page.getByRole('button',{name:'Khóa',exact:true}).click();await page.getByLabel('Lý do thao tác').fill('Kiểm tra timeout');await page.getByRole('button',{name:'Xác nhận',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('Chưa xác định kết quả');await expect(page.getByRole('button',{name:'Xác nhận',exact:true})).toBeDisabled();
  state.deny=true;await page.getByRole('button',{name:'Tải lại trạng thái'}).click();await expect(page.getByRole('heading',{name:'Không có quyền quản trị'})).toBeVisible();await expect(page.getByText('member@example.invalid',{exact:true})).toHaveCount(0);
});
