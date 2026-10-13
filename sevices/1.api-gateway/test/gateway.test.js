import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createGateway } from '../src/server.js';
const listen = (server) => new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server.address().port)));
const close = (server) => new Promise((resolve) => { server.closeAllConnections(); server.close(resolve); });
test('gateway forwards binary upload and identity without rewriting the body', async () => {
  let received;
  const backend = http.createServer(async (req, res) => {
    const chunks = []; for await (const chunk of req) chunks.push(chunk);
    received = { path: req.url, body: Buffer.concat(chunks), token: req.headers.authorization };
    res.setHeader('Content-Type', 'application/json'); res.end('{"cvId":"test"}');
  });
  const gateway = createGateway({ parserPort: await listen(backend), verifyJwt: async () => ({ sub: 'test' }) }); const port = await listen(gateway);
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
  const gateway = createGateway({ userPort: await listen(backend) }); const port = await listen(gateway);
  try {
    const reply = await fetch(`http://127.0.0.1:${port}/auth/register/verify`, {
      method: 'POST', body: '{}', headers: { 'X-CSRF-Protection': '1' },
    });
    assert.equal(reply.status, 200); assert.equal(seen.path, '/auth/register/verify');
    assert.equal(seen.csrf, '1'); assert.match(reply.headers.get('set-cookie'), /HttpOnly/);
  } finally { await close(gateway); await close(backend); }
});
