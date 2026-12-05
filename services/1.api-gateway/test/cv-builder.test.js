import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createGateway } from '../src/server.js';
const listen = s => new Promise(resolve => s.listen(0, '127.0.0.1', () => resolve(s.address().port)));
const close = s => new Promise(resolve => { s.closeAllConnections(); s.close(resolve); });
test('CV Builder allowlist protects internal endpoints and forwards PDF unchanged', async () => {
  const upstream=http.createServer((req,res)=>{req.resume();res.setHeader('Content-Type',req.url.endsWith('/pdf')?'application/pdf':'application/json');res.end(req.url.endsWith('/pdf')?'%PDF-fixture':'{}');});
  const gateway=createGateway({builderPort:await listen(upstream),verifyJwt:async()=>({sub:'owner'}),checkAccess:async()=>({role:'user',blocked:false})});
  const origin=`http://127.0.0.1:${await listen(gateway)}`,headers={Authorization:'Bearer synthetic'},id='11111111-1111-4111-8111-111111111111';
  try {
    for(const [method,path] of [['GET','/drafts'],['POST','/drafts'],['DELETE','/github-jobs'],['PUT',`/drafts/${id}`],['GET',`/drafts/${id}`],['POST',`/drafts/${id}/approve`],['POST',`/drafts/${id}/preview`],['POST',`/drafts/${id}/generate`],['POST',`/drafts/${id}/export`],['GET',`/jobs/${id}`],['GET',`/jobs/${id}/status`],['GET',`/deletions/${id}`],['DELETE',`/drafts/${id}`]]){
      assert.equal((await fetch(origin+'/api/cv-builder'+path,{method,headers})).status,200);
    }
    assert.equal((await fetch(origin+`/api/cv-builder/drafts/${id}/pdf-preview`,{method:'POST',headers})).status,200);
    assert.equal((await fetch(origin+`/api/cv-builder/drafts/${id}/pdf-preview`,{headers})).status,404);
    const pdf=await fetch(origin+`/api/cv-builder/jobs/${id}/pdf`,{headers});assert.equal(await pdf.text(),'%PDF-fixture');assert.equal(pdf.headers.get('cache-control'),'no-store');
    assert.equal((await fetch(origin+'/api/cv-builder/drafts')).status,401);
    for(const path of ['/api/internal/cv-builder/evidence','/api/cv-builder/admin','/api/cv-builder/cleanup_next'])assert.equal((await fetch(origin+path,{headers})).status,404);
  } finally {await close(gateway);await close(upstream);}
});
