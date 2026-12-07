import { test, expect } from '@playwright/test';

for(const width of [1440,390])test(`silent preparation and early click ${width}`,async({page})=>{
  test.setTimeout(60_000); // three synthetic 3.5 s reads plus 3 s debounces
  await page.setViewportSize({width,height:950});
  const jobs=new Map<string,{ready:number;ids:number[]}>();
  const creations:string[]=[],statusChecks:string[]=[];
  let bootstrapCount=0,repositoryCount=0,failNext=false,staleNext=false;
  const state=(id:string)=>Date.now()>=(jobs.get(id)?.ready??Infinity)?'REVIEW':'RUNNING';
  await page.route('**/auth/**',r=>r.fulfill({json:{accessToken:'synthetic',expiresIn:3600,user:{id:'owner',email:'demo@example.invalid',fullName:'Demo'}}}));
  await page.route('**/api/**',async r=>{
    const path=new URL(r.request().url()).pathname;
    if(path==='/api/admin/access')return r.fulfill({json:{role:'user',blocked:false}});
    if(path==='/api/github/status')return r.fulfill({json:{configured:true,connected:true}});
    if(path==='/api/cv-builder/bootstrap'){bootstrapCount++;return r.fulfill({json:{cvs:{items:[]},jobs:{items:[]},drafts:{items:[]}}});}
    if(path==='/api/github/repositories'){repositoryCount++;return r.fulfill({json:{items:[{repositoryId:8,name:'demo/alpha'},{repositoryId:9,name:'demo/beta'}]}});}
    if(path==='/api/github/jobs'&&r.request().method()==='POST'){
      const body=r.request().postDataJSON();
      creations.push(body.id);
      if(failNext){failNext=false;return r.fulfill({status:503,json:{detail:'Synthetic unavailable'}});}
      jobs.set(body.id,{ready:Date.now()+3500,ids:body.repositoryIds});
      await new Promise(resolve=>setTimeout(resolve,200));
      return r.fulfill({status:201,json:{id:body.id}});
    }
    // The explicit read checks the prepared job's status; a changed HEAD is reported as stale once.
    if(path.endsWith('/status')&&path.includes('/github/jobs/')){const id=path.split('/').at(-2)!;statusChecks.push(id);const stale=staleNext;staleNext=false;return r.fulfill({json:{id,state:state(id),usable:true,stale,repos:[]}});}
    return r.fulfill({json:{items:[]}});
  });
  await page.goto('/');
  if(width<800)await page.getByRole('button',{name:'Mở menu',exact:true}).click();
  await page.getByRole('button',{name:'GitHub, CV & Tạo PDF',exact:true}).click();
  const alpha=page.getByRole('checkbox',{name:'demo/alpha',exact:true});
  const beta=page.getByRole('checkbox',{name:'demo/beta',exact:true});
  const read=page.getByRole('button',{name:'Đọc repo đã chọn',exact:true});
  const ready=page.getByText('Đã có bằng chứng; bạn có thể tạo hồ sơ.',{exact:true});
  await expect(alpha).toBeEnabled();
  // Mount and activation each load the Builder once; measure only after both settled.
  await page.waitForLoadState('networkidle');
  const initialBootstrap=bootstrapCount,initialRepositories=repositoryCount;
  // Early click: worker processing remains visible, and debounce cannot duplicate it.
  await alpha.check();const coldStart=Date.now();await read.click();
  await expect(ready).toBeVisible({timeout:7000});const coldMs=Date.now()-coldStart;
  expect(creations).toHaveLength(1);
  await alpha.uncheck();await beta.check();
  await page.waitForTimeout(1600);expect(creations).toHaveLength(1);
  await alpha.check(); // reset the 3s debounce for the entire selected set
  await page.waitForTimeout(1700);expect(creations).toHaveLength(1);
  await expect.poll(()=>creations.length).toBe(2);
  await expect(read).toBeEnabled();
  await expect(page.getByText('Đang đọc trước…',{exact:true})).toHaveCount(0);
  // The selected visible job stays the previous explicit selection during prefetch.
  await expect(page.getByRole('combobox',{name:/^Lượt GitHub/})).toHaveValue(creations[0]);
  await expect.poll(()=>state(creations[1]),{timeout:6000}).toBe('REVIEW');
  const warmStart=Date.now();await read.click();
  await expect(page.getByRole('combobox',{name:/^Lượt GitHub/})).toHaveValue(creations[1]);
  await expect(ready).toBeVisible();const warmMs=Date.now()-warmStart;
  expect(warmMs).toBeLessThan(3000);expect(warmMs).toBeLessThan(coldMs);
  expect(creations).toHaveLength(2);expect(statusChecks).toContain(creations[1]);
  expect(bootstrapCount).toBe(initialBootstrap);expect(repositoryCount).toBe(initialRepositories);
  console.log(JSON.stringify({fixture:'synthetic worker 3500ms',width,coldMs,warmMs}));
  // Changed HEAD creates one replacement instead of presenting stale REVIEW.
  staleNext=true;await read.click();await expect.poll(()=>creations.length).toBe(3);
  await expect(ready).toBeVisible({timeout:7000});
  // Failed background creation is silent, manual retry preserves its UUID.
  await alpha.uncheck();failNext=true;
  // 3 s debounce plus scheduling delay under parallel load.
  await expect.poll(()=>creations.length,{timeout:10000}).toBe(4);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await read.click();await expect.poll(()=>creations.length).toBe(5);
  expect(creations[3]).toBe(creations[4]);
});
