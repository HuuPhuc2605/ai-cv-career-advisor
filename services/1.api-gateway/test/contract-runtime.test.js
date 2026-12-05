import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createGateway } from '../src/server.js';

const listen = server => new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve(server.address().port)));
const close = server => new Promise(resolve => { server.closeAllConnections(); server.close(resolve); });

test('gateway adds correlation to local errors and forwards a valid request id', async () => {
  let upstreamRequestId;
  const upstream = http.createServer((req, res) => {
    upstreamRequestId = req.headers['x-request-id'];
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ id: 'draft' }));
  });
  const gateway = createGateway({
    builderPort: await listen(upstream),
    verifyJwt: async () => ({ sub: 'owner' }),
    checkAccess: async () => ({ role: 'user', blocked: false }),
  });
  const base = `http://127.0.0.1:${await listen(gateway)}`;
  const requestId = '11111111-1111-4111-8111-111111111111';
  try {
    const response = await fetch(`${base}/api/cv-builder/drafts`, {
      headers: { Authorization: 'Bearer synthetic', 'X-Request-Id': requestId },
    });
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('x-request-id'), requestId);
    assert.equal(upstreamRequestId, requestId);

    const error = await fetch(`${base}/api/cv-builder/drafts`, { headers: { 'X-Request-Id': requestId } });
    const body = await error.json();
    assert.equal(error.status, 401);
    assert.equal(body.success, false);
    assert.equal(body.error.code, 'AUTH_UNAUTHORIZED');
    assert.equal(body.meta.requestId, requestId);
  } finally { await close(gateway); await close(upstream); }
});

test('gateway normalizes CV Builder and Workflow JSON errors without touching PDF success', async () => {
  const upstream = http.createServer((req, res) => {
    if (req.url.endsWith('/pdf')) {
      res.statusCode = 200;
      res.setHeader('Content-Type', 'application/pdf');
      res.end('%PDF-fixture');
      return;
    }
    res.statusCode = req.url.startsWith('/internal/workflows') ? 503 : 409;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify(req.url.startsWith('/internal/workflows')
      ? { detail: 'workflow unavailable' }
      : { detail: 'version conflict' }));
  });
  const port = await listen(upstream);
  const gateway = createGateway({
    builderPort: port,
    workflowPort: port,
    verifyJwt: async () => ({ sub: 'owner' }),
    checkAccess: async () => ({ role: 'user', blocked: false }),
  });
  const base = `http://127.0.0.1:${await listen(gateway)}`;
  const headers = { Authorization: 'Bearer synthetic', 'Content-Type': 'application/json' };
  const id = '11111111-1111-4111-8111-111111111111';
  try {
    const builder = await fetch(`${base}/api/cv-builder/drafts/${id}/approve`, { method: 'POST', headers, body: '{}' });
    const builderBody = await builder.json();
    assert.equal(builder.status, 409);
    assert.equal(builderBody.error.message, 'version conflict');
    assert.equal(builderBody.error.code, 'CONFLICT_UPSTREAM');
    assert.ok(builderBody.meta.requestId);

    const workflow = await fetch(`${base}/api/workflows/${id}`, { headers });
    const workflowBody = await workflow.json();
    assert.equal(workflow.status, 503);
    assert.equal(workflowBody.error.message, 'workflow unavailable');
    assert.equal(workflowBody.error.code, 'DEPENDENCY_UPSTREAM_ERROR');

    const pdf = await fetch(`${base}/api/cv-builder/jobs/${id}/pdf`, { headers });
    assert.equal(pdf.status, 200);
    assert.equal(await pdf.text(), '%PDF-fixture');
    assert.equal(pdf.headers.get('content-type'), 'application/pdf');
    assert.ok(pdf.headers.get('x-request-id'));
  } finally { await close(gateway); await close(upstream); }
});

test('gateway rejects malformed JSON for Workflow and CV Builder before forwarding', async () => {
  let forwarded = 0;
  const upstream = http.createServer((req, res) => { forwarded += 1; req.resume(); res.end('{}'); });
  const port = await listen(upstream);
  const gateway = createGateway({
    builderPort: port,
    workflowPort: port,
    verifyJwt: async () => ({ sub: 'owner' }),
    checkAccess: async () => ({ role: 'user', blocked: false }),
  });
  const base = `http://127.0.0.1:${await listen(gateway)}`;
  const headers = { Authorization: 'Bearer synthetic', 'Content-Type': 'application/json' };
  try {
    for (const path of ['/api/workflows', '/api/cv-builder/drafts']) {
      const response = await fetch(`${base}${path}`, { method: 'POST', headers, body: '{broken' });
      const body = await response.json();
      assert.equal(response.status, 422);
      assert.equal(body.error.code, 'VALIDATION_INVALID_JSON');
      assert.ok(body.meta.requestId);
    }
    assert.equal(forwarded, 0);
  } finally { await close(gateway); await close(upstream); }
});
