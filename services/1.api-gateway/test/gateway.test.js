import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createGateway } from '../src/server.js';
const listen = (server) => new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server.address().port)));
// The gateway answers 413 before reading an oversized body, so the upload itself may be reset.
const rejectedStatus = (url, headers, size) => new Promise((resolve, reject) => {
  const req = http.request(url, { method: 'POST', headers: { ...headers, 'Content-Length': size } }, res => { res.resume(); resolve(res.statusCode); });
  req.on('error', reject);
  req.end(Buffer.alloc(size));
});
const close = (server) => new Promise((resolve) => { server.closeAllConnections(); server.close(resolve); });

test('advisor routes use fixed authenticated upstream with bounded allowlist', async () => {
  const seen = [];
  const backend = http.createServer((req, res) => { seen.push([req.method, req.url]); req.resume(); res.end('{}'); });
  const gateway = createGateway({ checkAccess: async () => ({role:'user',blocked:false}), advisorPort: await listen(backend), verifyJwt: async () => ({ sub: 'test' }) });
  const base = `http://127.0.0.1:${await listen(gateway)}`;
  const headers = { Authorization: 'Bearer synthetic' };
  const id = '00000000-0000-4000-8000-000000000001';
  try {
    for (const [method, path] of [['GET', '/chat/contexts?kind=cv'], ['POST', '/chat/sessions'],
      ['GET', '/chat/sessions'], ['GET', `/chat/sessions/${id}`], ['DELETE', `/chat/sessions/${id}`],
      ['POST', `/chat/sessions/${id}/messages`], ['POST', `/chat/sessions/${id}/transcriptions?language=vi`], ['POST', `/chat/sessions/${id}/speech`], ['GET','/github/status'], ['POST','/github/link'],
      ['POST','/github/callback'], ['GET','/github/repositories'], ['GET','/github/jobs'],
      ['POST','/github/jobs'], ['GET',`/github/jobs/${id}`], ['GET',`/github/jobs/${id}/status`], ['DELETE',`/github/jobs/${id}`],
      ['POST',`/github/jobs/${id}/preview`], ['POST',`/github/jobs/${id}/generate`],
      ['POST',`/github/jobs/${id}/retry?repositoryId=8`], ['DELETE','/github/connection?purge=true']]) {
      assert.equal((await fetch(base + '/api' + path, { method, headers })).status, 200);
      assert.deepEqual(seen.at(-1), [method, path]);
    }
    assert.equal((await fetch(base + '/api/chat/sessions')).status, 401);
    assert.equal((await fetch(base + '/api/chat/admin', { headers })).status, 404);
    assert.equal((await fetch(base + '/api/github/status')).status,401);
    assert.equal((await fetch(base + '/api/github/admin',{headers})).status,404);
    assert.equal((await fetch(base + '/api/github/callback',{headers})).status,404);
    assert.equal((await fetch(base + `/api/chat/sessions/${id}`, { method: 'PUT', headers })).status, 404);
    assert.equal((await fetch(base + `/api/chat/sessions/${id}/transcriptions`, { headers })).status, 404);
    // Recorded answers may reach 2 MB; anything larger stops at the gateway.
    const audio = { ...headers, 'Content-Type': 'audio/webm' };
    const url = base + `/api/chat/sessions/${id}/transcriptions?language=vi`;
    assert.equal((await fetch(url, { method: 'POST', headers: audio, body: new Uint8Array(1536 * 1024) })).status, 200);
    assert.equal(await rejectedStatus(url, audio, 2 * 1024 * 1024 + 1), 413);
    assert.equal(await rejectedStatus(base + `/api/chat/sessions/${id}/messages`, audio, 65 * 1024), 413);
  } finally { await close(gateway); await close(backend); }
});

test('matching routes reach fixed Matcher/Parser/Workflow upstreams and reject writes to catalog', async () => {
  const received = [];
  const backend = http.createServer(async (req, res) => {
    const chunks = []; for await (const chunk of req) chunks.push(chunk);
    received.push({ path: req.url, size: Buffer.concat(chunks).length, method: req.method });
    res.setHeader('Content-Type', 'application/json'); res.end('{}');
  });
  const port = await listen(backend);
  const gateway = createGateway({ checkAccess: async () => ({role:'user',blocked:false}), parserPort: port, matcherPort: port, workflowPort: port, verifyJwt: async () => ({ sub: 'test' }) });
  const base = `http://127.0.0.1:${await listen(gateway)}`;
  const headers = { Authorization: 'Bearer synthetic', 'Content-Type': 'application/json' };
  try {
    for (const path of ['/api/careers', '/api/matches/task_test']) assert.equal((await fetch(base + path, { headers })).status, 200);
    const revisionBody = JSON.stringify({ data: 'x'.repeat(69988) });
    assert.equal((await fetch(base + '/api/documents/cv_test/revisions', { method: 'POST', headers, body: revisionBody })).status, 200);
    assert.equal((await fetch(base + '/api/documents/revisions/rev_test/confirm', { method: 'POST', headers })).status, 200);
    assert.equal((await fetch(base + '/api/workflows/matches', { method: 'POST', headers, body: '{}' })).status, 200);
    assert.equal((await fetch(base + '/api/careers', { method: 'POST', headers, body: '{}' })).status, 404);
    assert.equal((await fetch(base + '/api/matches/task_test', { method: 'DELETE', headers })).status, 404);
    assert.deepEqual(received.map(r => r.path), ['/careers', '/matches/task_test', '/documents/cv_test/revisions', '/documents/revisions/rev_test/confirm', '/internal/workflows/matches']);
    assert.equal(received[2].size, Buffer.byteLength(revisionBody));
    for (const path of ['/api/documents?type=jd', '/api/documents/cv_test/extractions', '/api/documents/cv_test/extractions/job_old', '/api/documents/revisions/rev_old', '/api/matches?mode=specific_jd', '/api/matches/task_old/history']) {
      assert.equal((await fetch(base + path, { headers })).status, 200);
      assert.equal(received.at(-1).path, path.replace('/api', ''));
      assert.equal((await fetch(base + path, { method: 'DELETE', headers })).status, 404);
    }
  } finally { await close(gateway); await close(backend); }
});
test('gateway forwards binary upload and identity without rewriting the body', async () => {
  let received;
  const backend = http.createServer(async (req, res) => {
    const chunks = []; for await (const chunk of req) chunks.push(chunk);
    received = { path: req.url, body: Buffer.concat(chunks), token: req.headers.authorization };
    res.setHeader('Content-Type', 'application/json'); res.end('{"cvId":"test"}');
  });
  const gateway = createGateway({ checkAccess: async () => ({role:'user',blocked:false}), parserPort: await listen(backend), verifyJwt: async () => ({ sub: 'test' }) }); const port = await listen(gateway);
  try {
    const reply = await fetch(`http://127.0.0.1:${port}/api/documents?filename=test.pdf`, {
      method: 'POST', body: '%PDF-test', headers: { Authorization: 'Bearer fake' },
    });
    assert.equal(reply.status, 200); assert.equal(received.path, '/documents?filename=test.pdf');
    assert.equal(received.body.toString(), '%PDF-test'); assert.equal(received.token, 'Bearer fake');
  } finally { await close(gateway); await close(backend); }
});
test('gateway blocks missing authentication, untrusted origins and internal routes', async () => {
  const gateway = createGateway(); const port = await listen(gateway);
  try {
    const base = `http://127.0.0.1:${port}`;
    assert.equal((await fetch(base + '/api/documents/cv')).status, 401);
    assert.equal((await fetch(base + '/auth/login', { method: 'POST', headers: { Origin: 'https://evil.test' } })).status, 403);
    assert.equal((await fetch(base + '/internal/admin/workflows')).status, 404);
  } finally { await close(gateway); }
});

test('gateway keeps nested auth routes, CSRF and HttpOnly refresh cookies', async () => {
  let seen;
  const backend = http.createServer((req, res) => {
    seen = { path: req.url, csrf: req.headers['x-csrf-protection'] };
    res.setHeader('Set-Cookie', 'cviva_refresh=fake; HttpOnly; Path=/auth; SameSite=Lax');
    res.end('{}');
  });
  const gateway = createGateway({ checkAccess: async () => ({role:'user',blocked:false}), userPort: await listen(backend) }); const port = await listen(gateway);
  try {
    const reply = await fetch(`http://127.0.0.1:${port}/auth/register/verify`, {
      method: 'POST', body: '{}', headers: { 'X-CSRF-Protection': '1' },
    });
    assert.equal(reply.status, 200); assert.equal(seen.path, '/auth/register/verify');
    assert.equal(seen.csrf, '1'); assert.match(reply.headers.get('set-cookie'), /HttpOnly/);
  } finally { await close(gateway); await close(backend); }
});

test('gateway preserves string error messages from the User Service', async () => {
  const message = 'Email ho\u1eb7c m\u1eadt kh\u1ea9u kh\u00f4ng \u0111\u00fang.';
  const backend = http.createServer((_req, res) => {
    res.statusCode = 401;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ error: message }));
  });
  const gateway = createGateway({ userPort: await listen(backend) });
  const port = await listen(gateway);
  try {
    const response = await fetch(`http://127.0.0.1:${port}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Protection': '1' },
      body: JSON.stringify({ email: 'test@example.com', password: 'wrong-password' }),
    });
    const body = await response.json();
    assert.equal(response.status, 401);
    assert.equal(body.error.message, message);
    assert.equal(body.error.code, 'REQUEST_REJECTED');
  } finally { await close(gateway); await close(backend); }
});
