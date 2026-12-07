import assert from 'node:assert/strict';
import { test } from 'node:test';
import { hasNewUses, isRepoUses, repoUseLines, usesHeading } from './repoUses.ts';

const uses={id:'repo-uses-8',content:'• FastAPI: dùng cho các API — app/routes/orders.py\n• Redis: được sử dụng trong dự án — requirements.txt'};

test('generated technology bullets are read for the matching repository only',()=>{
  assert.deepEqual(repoUseLines(8,[uses]),['• FastAPI: dùng cho các API — app/routes/orders.py','• Redis: được sử dụng trong dự án — requirements.txt']);
  assert.deepEqual(repoUseLines(3,[uses]),[]);
});

test('bullets already saved in the project section are carried when no generated section exists',()=>{
  const saved={id:'repo-project-8',content:'org/shop\nShop API\nKinh nghiệm công nghệ:\n• FastAPI: dùng cho các API — app/routes/orders.py\nNguồn: README.md'};
  assert.deepEqual(repoUseLines(8,[],saved),['• FastAPI: dùng cho các API — app/routes/orders.py']);
});

test('a saved project section is replaced only when new bullets are missing from it',()=>{
  const stale={id:'repo-project-8',content:'org/shop\nShop API'};
  const merged={id:'repo-project-8',content:`org/shop\nShop API\n${usesHeading('vi')}\n${uses.content}`};
  assert.equal(hasNewUses(8,[uses],stale),true);
  assert.equal(hasNewUses(8,[uses],merged),false);
  assert.equal(hasNewUses(8,[],stale),false);
});

test('generated sections are recognised and the heading is localised',()=>{
  assert.equal(isRepoUses(uses),true);
  assert.equal(isRepoUses({id:'repo-project-8'}),false);
  assert.equal(usesHeading('en'),'Technology experience:');
});
