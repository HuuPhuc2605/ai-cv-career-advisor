const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../src/app');
const { loadEnv } = require('../src/config/env');
const config = loadEnv({ SUPABASE_URL: 'https://example.supabase.co', SUPABASE_PUBLISHABLE_KEY: 'fixture', RATE_LIMIT_MAX: '1000' });
const id = '11111111-1111-4111-8111-111111111111';

test('old token is blocked at login, refresh and direct profile; state outage fails closed', async t => {
  let blocked = false, unavailable = false;
  const supabase = { request: async path => {
    if (path.includes('/token?')) return { access_token: 'valid', refresh_token: 'refresh', expires_in: 3600 };
    if (path === '/auth/v1/user') return { id, email: 'synthetic@example.invalid', email_confirmed_at: '2026-10-01' };
    if (path.endsWith('/user_access')) {
      if (unavailable) { const error = new Error('Fixture'); error.statusCode = 503; throw error; }
      return { userId: id, role: 'user', blocked, version: 1 };
    }
    if (path.includes('/profiles')) return [{ id, full_name: 'Synthetic' }];
    return null;
  } };
  const server = createApp({ config, supabase, verifyJwt: async () => ({ sub: id }) }).listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  t.after(() => { server.closeAllConnections(); server.close(); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const headers = { Authorization: 'Bearer valid', 'Content-Type': 'application/json', 'X-CSRF-Protection': '1' };
  assert.equal((await fetch(base + '/auth/profile', { headers })).status, 200);
  blocked = true;
  assert.equal((await fetch(base + '/auth/profile', { headers })).status, 403);
  assert.equal((await fetch(base + '/auth/login', { method: 'POST', headers, body: '{"email":"synthetic@example.invalid","password":"password123"}' })).status, 403);
  assert.equal((await fetch(base + '/auth/refresh', { method: 'POST', headers: { ...headers, Cookie: 'cviva_refresh=fixture' } })).status, 403);
  unavailable = true;
  assert.equal((await fetch(base + '/admin/access', { headers })).status, 503);
});

test('Admin API derives actor from JWT, validates expected version and requires CSRF', async t => {
  const calls = [];
  const supabase = { request: async (path, options = {}) => {
    if (path === '/auth/v1/user') return { id, email: 'synthetic@example.invalid', email_confirmed_at: '2026-10-01' };
    if (path.endsWith('/user_access')) return { userId: id, role: 'admin', blocked: false, version: 1 };
    if (path.endsWith('/user_admin')) { calls.push(options); return { userId: id, version: 2 }; }
    return null;
  } };
  const server = createApp({ config, supabase, verifyJwt: async () => ({ sub: id }) }).listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  t.after(() => { server.closeAllConnections(); server.close(); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const headers = { Authorization: 'Bearer valid', 'Content-Type': 'application/json', 'X-CSRF-Protection': '1' };
  const body = { role: 'admin', blocked: false, expectedVersion: 1, reason: 'Synthetic review' };
  assert.equal((await fetch(base + `/admin/users/${id}`, { method: 'PUT', headers, body: JSON.stringify(body) })).status, 200);
  assert.equal(calls[0].token, 'valid');
  assert.equal(calls[0].body.p_args.userId, id);
  assert.equal(calls[0].body.p_actor, undefined);
  assert.equal((await fetch(base + `/admin/users/${id}`, { method: 'PUT', headers, body: JSON.stringify({ ...body, expectedVersion: -1 }) })).status, 400);
  assert.equal((await fetch(base + `/admin/users/${id}`, { method: 'PUT', headers: { ...headers, 'X-CSRF-Protection': '' }, body: JSON.stringify(body) })).status, 403);
  assert.equal((await fetch(base + '/admin/users')).status, 401);
});
