const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../src/app');
const { loadEnv } = require('../src/config/env');
const { createSupabase } = require('../src/config/supabase');
const { createAuthService } = require('../src/services/auth.service');
const { createVerifier } = require('../src/utils/jwt.utils');
const AppError = require('../src/utils/httpError');

const id = '11111111-1111-4111-8111-111111111111';
const config = loadEnv({ SUPABASE_URL: 'https://example.supabase.co', SUPABASE_PUBLISHABLE_KEY: 'test-key', RATE_LIMIT_MAX: '1000' });
const user = { id, email: 'test@example.com', email_confirmed_at: '2026-10-02', user_metadata: { full_name: 'Test' } };

async function fixture(t, handler) {
  const calls = [];
  const supabase = { request: async (path, options = {}) => {
    calls.push({ path, ...options });
    if (handler) { const result = await handler(path, options); if (result !== undefined) return result; }
    if (path.startsWith('/auth/v1/token')) return { access_token: 'access', refresh_token: 'refresh', expires_in: 3600, user };
    if (path === '/auth/v1/user') return user;
    if (path === '/rest/v1/rpc/user_access') return {userId:id,role:'user',blocked:false,version:0};
    if (path.startsWith('/rest/v1/profiles')) return [{ id, full_name: 'Test' }];
    if (path.startsWith('/rest/v1/training_consents')) return [];
    return null;
  } };
  const app = createApp({ config, supabase, verifyJwt: async (token) => {
    if (token !== 'access') { const error = new Error('Invalid'); error.statusCode = 401; throw error; }
    return { sub: id };
  } });
  const server = app.listen(0, '127.0.0.1');
  await new Promise((resolve) => server.once('listening', resolve));
  t.after(() => new Promise((resolve) => { server.close(resolve); server.closeAllConnections(); }));
  const request = (path, body, headers = {}, method = 'POST') => fetch(`http://127.0.0.1:${server.address().port}${path}`, {
    method, headers: { 'Content-Type': 'application/json', 'X-CSRF-Protection': '1', Origin: config.origins[0], ...headers },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  return { request, calls };
}

test('login returns HttpOnly cookie without refresh token in JSON', async (t) => {
  const { request } = await fixture(t);
  const response = await request('/auth/login', { email: user.email, password: 'password123' });
  assert.equal(response.status, 200);
  assert.match(response.headers.get('set-cookie'), /cviva_refresh=refresh.*HttpOnly/i);
  assert.match(response.headers.get('set-cookie'), /Path=\/auth/);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  const data = await response.json();
  assert.equal(data.accessToken, 'access');
  assert.equal(data.refreshToken, undefined);
  assert.equal(data.user.id, id);
});

test('login reports invalid credentials instead of an expired-session message', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path.includes('grant_type=password')) throw new AppError(400, 'Thông tin xác thực không hợp lệ hoặc đã hết hạn.');
  });
  const response = await request('/auth/login', { email: user.email, password: 'wrong-password' });
  assert.equal(response.status, 401);
  assert.deepEqual(await response.json(), { error: 'Email hoặc mật khẩu không đúng.' });
});

test('correlation id is preserved or generated for auth responses', async (t) => {
  const { request } = await fixture(t);
  const incoming = '7cdb8f4f-1b43-4e9c-93f1-f4ce9dca8120';
  const preserved = await request('/auth/login', { email: user.email, password: 'password123' }, { 'X-Request-Id': incoming });
  assert.equal(preserved.headers.get('x-request-id'), incoming);
  const generated = await request('/auth/login', { email: user.email, password: 'password123' });
  assert.match(generated.headers.get('x-request-id'), /^[0-9a-f-]{36}$/i);
});

test('cross-origin and missing CSRF header cannot invoke auth', async (t) => {
  const { request, calls } = await fixture(t);
  assert.equal((await request('/auth/login', {}, { Origin: 'https://evil.example' })).status, 403);
  assert.equal((await request('/auth/refresh', {}, { 'X-CSRF-Protection': '' })).status, 403);
  assert.equal(calls.length, 0);
});

test('refresh uses cookie only, ignores body token and shares concurrent rotation', async (t) => {
  const { request, calls } = await fixture(t, async (path) => {
    if (path.includes('grant_type=refresh_token')) await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal((await request('/auth/refresh', { refreshToken: 'body-token' })).status, 401);
  const responses = await Promise.all([1, 2, 3].map(() => request('/auth/refresh', {}, { Cookie: 'cviva_refresh=old' })));
  assert.ok(responses.every((response) => response.status === 200));
  const rotations = calls.filter((call) => call.path.includes('grant_type=refresh_token'));
  assert.equal(rotations.length, 1);
  assert.equal(rotations[0].body.refresh_token, 'old');
});

test('logout clears cookie, succeeds and revokes local session', async (t) => {
  const { request, calls } = await fixture(t);
  const response = await request('/auth/logout', {}, { Cookie: 'cviva_refresh=old' });
  assert.equal(response.status, 200);
  assert.match(response.headers.get('set-cookie'), /Expires=Thu, 01 Jan 1970/);
  assert.ok(calls.some((call) => call.path === '/auth/v1/logout?scope=local'));
});

test('logout upstream failure clears browser cookie but reports failure', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path.includes('/logout')) { const error = new Error('Unavailable'); error.statusCode = 503; throw error; }
  });
  const response = await request('/auth/logout', {}, { Authorization: 'Bearer access' });
  assert.equal(response.status, 503);
  assert.match(response.headers.get('set-cookie'), /Expires=Thu, 01 Jan 1970/);
});

test('profile ownership derives from verified identity and data uses user JWT', async (t) => {
  const { request, calls } = await fixture(t);
  const response = await request('/auth/profile', { fullName: 'Updated', id: 'other-user', email: 'other@example.com' }, { Authorization: 'Bearer access' }, 'PUT');
  assert.equal(response.status, 200);
  const patch = calls.find((call) => call.method === 'PATCH');
  assert.ok(patch.path.includes(id));
  assert.equal(patch.token, 'access');
  assert.deepEqual(patch.body, { full_name: 'Updated' });
  assert.equal((await request('/auth/profile', undefined, {}, 'GET')).status, 401);
});

test('consent is false by default and requires actual boolean', async (t) => {
  const { request, calls } = await fixture(t);
  const response = await request('/auth/profile/consent', undefined, { Authorization: 'Bearer access' }, 'GET');
  assert.equal((await response.json()).granted, false);
  assert.equal((await request('/auth/profile/consent', { granted: 'true' }, { Authorization: 'Bearer access' }, 'PUT')).status, 400);
  assert.equal(calls.filter((call) => call.method === 'POST' && call.path.includes('training_consents')).length, 0);
});

test('invalid email/password/OTP rejected before provider requests', async (t) => {
  const { request, calls } = await fixture(t);
  assert.equal((await request('/auth/register', { email: 'bad', password: 'short', fullName: '' })).status, 400);
  assert.equal((await request('/auth/register/verify', { email: user.email, otp: 'abcdef' })).status, 400);
  assert.equal(calls.length, 0);
});

test('recovery session never exposed and is revoked after password update', async (t) => {
  const { request, calls } = await fixture(t, (path, options) => {
    if (path === '/auth/v1/verify') return { access_token: 'recovery-secret', refresh_token: 'recovery-refresh' };
    if (path === '/auth/v1/user' && options.method === 'PUT') return user;
  });
  const response = await request('/auth/password/reset', { email: user.email, otp: '12345678', newPassword: 'newpassword123' });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('set-cookie'), null);
  assert.ok(!(await response.text()).includes('recovery-secret'));
  assert.ok(calls.some((call) => call.path.includes('/logout') && call.token === 'recovery-secret'));
});

test('failed profile creation does not claim login success', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path.startsWith('/rest/')) return [];
  });
  const response = await request('/auth/login', { email: user.email, password: 'password123' });
  assert.equal(response.status, 503);
  assert.equal(response.headers.get('set-cookie'), null);
});

test('Supabase transport masks secrets, timeout and provider errors', async () => {
  const offline = createSupabase(config, async () => { throw new Error('secret-token'); });
  await assert.rejects(offline.request('/auth/v1/user'), (error) => error.statusCode === 503 && !error.message.includes('secret-token'));
  const limited = createSupabase(config, async () => new Response('secret', { status: 429 }));
  await assert.rejects(limited.request('/auth/v1/user'), (error) => error.statusCode === 429);
  const malformed = createSupabase(config, async () => new Response('{', { status: 200 }));
  await assert.rejects(malformed.request('/auth/v1/user'), (error) => error.statusCode === 502);
});

test('refresh retry after failure and users do not share sessions', async () => {
  let attempts = 0;
  const auth = createAuthService({ request: async (path, options) => {
    if (path.includes('/token')) {
      attempts++;
      if (attempts === 1) throw new Error('network');
      return { access_token: options.body.refresh_token, refresh_token: 'next', expires_in: 10 };
    }
    return user;
  } }, { profile: async () => user }, async () => ({ sub: id }));
  await assert.rejects(auth.refresh('one'));
  const results = await Promise.all([auth.refresh('one'), auth.refresh('two')]);
  assert.deepEqual(results.map((result) => result.accessToken), ['one', 'two']);
});

test('JWKS validates signature, issuer, audience, expiry and user role', async () => {
  const { generateKeyPair, exportJWK, createLocalJWKSet, SignJWT } = await import('jose');
  const { privateKey, publicKey } = await generateKeyPair('ES256');
  const jwk = await exportJWK(publicKey);
  jwk.kid = 'test';
  const verify = createVerifier(config, createLocalJWKSet({ keys: [jwk] }));
  const sign = (issuer = config.issuer, audience = 'authenticated', expiry = '5m', role = 'authenticated') =>
    new SignJWT({ role, session_id: 'test-session' }).setProtectedHeader({ alg: 'ES256', kid: 'test' }).setSubject(id).setIssuedAt().setIssuer(issuer).setAudience(audience).setExpirationTime(expiry).sign(privateKey);
  assert.equal((await verify(await sign())).sub, id);
  for (const token of [await sign('https://evil.example'), await sign(config.issuer, 'wrong'), await sign(config.issuer, 'authenticated', '-1s'), await sign(config.issuer, 'authenticated', '5m', 'service_role'), 'invalid']) {
    await assert.rejects(verify(token), (error) => error.statusCode === 401);
  }
});

test('production requires secure cookies and explicit origins', () => {
  assert.throws(() => loadEnv({ NODE_ENV: 'production', SUPABASE_URL: config.supabaseUrl, SUPABASE_PUBLISHABLE_KEY: 'key' }));
  assert.throws(() => loadEnv({ SUPABASE_URL: config.supabaseUrl, SUPABASE_PUBLISHABLE_KEY: 'key', COOKIE_SAME_SITE: 'none', COOKIE_SECURE: 'false' }));
});

test('register, verify, resend and forgot use correct Supabase operations', async (t) => {
  const { request, calls } = await fixture(t, (path) => {
    if (path === '/auth/v1/signup') return { user };
    if (path === '/auth/v1/verify') return { access_token: 'verified' };
  });
  const registration = await request('/auth/register', { email: user.email, password: 'password123', fullName: ' Test ' });
  assert.equal(registration.status, 200);
  assert.equal((await registration.json()).requiresVerification, true);
  assert.equal(registration.headers.get('set-cookie'), null);
  assert.equal(calls.find((call) => call.path.includes('/signup')).body.data.full_name, 'Test');
  assert.equal((await request('/auth/register/verify', { email: user.email, otp: '12345678' })).status, 200);
  assert.equal(calls.find((call) => call.path === '/auth/v1/verify').body.type, 'email');
  assert.equal((await request('/auth/register/resend', { email: user.email })).status, 200);
  assert.equal((await request('/auth/password/forgot', { email: user.email })).status, 200);
  assert.ok(calls.some((call) => call.path === '/auth/v1/resend' && call.body.type === 'signup'));
  assert.ok(calls.some((call) => call.path === '/auth/v1/recover'));
});

test('expired OTP does not yield a verified account', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path === '/auth/v1/verify') { const error = new Error('Invalid OTP'); error.statusCode = 400; throw error; }
  });
  const response = await request('/auth/register/verify', { email: user.email, otp: '12345678' });
  assert.equal(response.status, 400);
  assert.equal(response.headers.get('set-cookie'), null);
});

test('password change verifies current password and binds update to same user', async (t) => {
  const { request, calls } = await fixture(t);
  const response = await request('/auth/profile/password', { currentPassword: 'old-password', newPassword: 'new-password' }, { Authorization: 'Bearer access' }, 'PUT');
  assert.equal(response.status, 200);
  assert.ok(calls.some((call) => call.path.includes('grant_type=password') && call.body.email === user.email));
  assert.ok(calls.some((call) => call.method === 'PUT' && call.body.password === 'new-password'));
  assert.ok(calls.some((call) => call.path.includes('/logout')));
});

test('wrong current password prevents password update', async (t) => {
  const { request, calls } = await fixture(t, (path) => {
    if (path.includes('grant_type=password')) { const error = new Error('Wrong password'); error.statusCode = 400; throw error; }
  });
  assert.equal((await request('/auth/profile/password', { currentPassword: 'wrong', newPassword: 'new-password' }, { Authorization: 'Bearer access' }, 'PUT')).status, 400);
  assert.equal(calls.filter((call) => call.method === 'PUT').length, 0);
});

test('consent write returns only confirmed provider value and owner', async (t) => {
  const { request, calls } = await fixture(t, (path, options) => {
    if (path.includes('/training_consents') && options.method === 'POST') return [{ user_id: id, granted: true, updated_at: '2026-10-02' }];
  });
  const response = await request('/auth/profile/consent', { granted: true, userId: 'someone-else' }, { Authorization: 'Bearer access' }, 'PUT');
  assert.equal(response.status, 200);
  assert.equal((await response.json()).granted, true);
  const call = calls.find((entry) => entry.path.includes('/training_consents'));
  assert.deepEqual(call.body, { user_id: id, granted: true });
  assert.equal(call.token, 'access');
});

test('transient profile failure after refresh preserves rotated cookie for retry', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path.startsWith('/rest/')) { const error = new Error('Database unavailable'); error.statusCode = 503; throw error; }
  });
  const response = await request('/auth/refresh', {}, { Cookie: 'cviva_refresh=old' });
  assert.equal(response.status, 503);
  assert.match(response.headers.get('set-cookie'), /cviva_refresh=refresh/);
  assert.equal((await response.json()).refreshToken, undefined);
});

test('expired refresh clears cookie, provider outage retains existing cookie', async (t) => {
  let status = 401;
  const { request } = await fixture(t, (path) => {
    if (path.includes('grant_type=refresh_token')) { const error = new Error('Refresh failed'); error.statusCode = status; throw error; }
  });
  const response = await request('/auth/refresh', {}, { Cookie: 'cviva_refresh=expired' });
  assert.equal(response.status, 401);
  assert.match(response.headers.get('set-cookie'), /Expires=Thu, 01 Jan 1970/);
  status = 503;
  const unavailable = await request('/auth/refresh', {}, { Cookie: 'cviva_refresh=valid' });
  assert.equal(unavailable.status, 503);
  assert.equal(unavailable.headers.get('set-cookie'), null);
});

test('profile creation uses ignore-duplicates and re-reads persisted profile', async () => {
  const { createUserRepository } = require('../src/repositories/user.repository');
  let reads = 0;
  let insert;
  const users = createUserRepository({ request: async (path, options) => {
    if (options.method === 'POST') { insert = options; return null; }
    return ++reads === 1 ? [] : [{ id, full_name: 'Existing name' }];
  } });
  assert.equal((await users.profile(user, 'access')).fullName, 'Existing name');
  assert.equal(insert.headers.Prefer, 'resolution=ignore-duplicates');
  assert.equal(insert.body.id, id);
});

test('verified JWT with mismatched provider identity cannot access profile', async (t) => {
  const { request } = await fixture(t, (path) => {
    if (path === '/auth/v1/user') return { ...user, id: '22222222-2222-4222-8222-222222222222' };
  });
  assert.equal((await request('/auth/profile', undefined, { Authorization: 'Bearer access' }, 'GET')).status, 401);
});
