import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createGateway } from '../src/server.js';
const listen = s => new Promise(resolve => s.listen(0,'127.0.0.1',()=>resolve(s.address().port)));
const close = s => new Promise(resolve => {s.closeAllConnections();s.close(resolve);});

test('live status check blocks old JWT, revoked admin and outage before forwarding', async () => {
  let blocked=false, role='admin', unavailable=false, forwards=0;
  const upstream=http.createServer((req,res)=>{
    if(req.url==='/admin/access') {
      if(unavailable){res.writeHead(503);res.end('{}');return;}
      res.setHeader('Content-Type','application/json');res.end(JSON.stringify({role,blocked})); return;
    }
    forwards++; req.resume(); res.end('{}');
  });
  const port=await listen(upstream);
  const gateway=createGateway({userPort:port,matcherPort:port,parserPort:port,verifyJwt:async()=>({sub:'verified'})});
  const base=`http://127.0.0.1:${await listen(gateway)}`,headers={Authorization:'Bearer same-token','X-CSRF-Protection':'1'};
  try {
    assert.equal((await fetch(base+'/api/admin/catalog',{headers})).status,200);
    blocked=true;
    assert.equal((await fetch(base+'/api/documents/cv',{headers})).status,403);
    blocked=false;role='user';
    assert.equal((await fetch(base+'/api/admin/catalog',{headers})).status,403);
    unavailable=true;
    assert.equal((await fetch(base+'/api/documents/cv',{headers})).status,503);
    assert.equal(forwards,1);
    assert.equal((await fetch(base+'/internal/admin/workflows',{headers})).status,404);
    assert.equal((await fetch(base+'/api/admin/catalog/arbitrary/delete',{method:'POST',headers})).status,404);
  } finally {await close(gateway);await close(upstream);}
});
