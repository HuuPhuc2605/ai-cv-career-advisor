import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createApiClient, ApiError } from './client.ts';

const user = { id: 'user-1', email: 'fake@example.com', fullName: 'Fake' };
const session = (token = 'access') => ({ accessToken: token, expiresIn: 3600, user });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

test('binary upload preserves body and idempotency key across a shared auth refresh', async () => {
  const bodies: unknown[] = [];
  const keys: (string | null)[] = [];
  let refreshes = 0;
  const client = createApiClient(async (input, init) => {
    if (String(input).endsWith('/login')) return json(session('old'));
    if (String(input).endsWith('/session')) { refreshes++; return json(session('new')); }
    assert.equal(String(input), '/api/documents?filename=fake.pdf');
    bodies.push(init?.body); keys.push(new Headers(init?.headers).get('Idempotency-Key'));
    assert.equal(new Headers(init?.headers).get('Content-Type'), 'application/octet-stream');
    return new Headers(init?.headers).get('Authorization') === 'Bearer new' ? json({ cvId: 'cv' }, 201) : json({ detail: 'expired' }, 401);
  });
  await client.login('fake@example.com', 'fake');
  const body = new Blob(['%PDF-test']);
  await client.request('/documents?filename=fake.pdf', { method: 'POST', authenticated: true, gateway: true, body, idempotencyKey: 'same-id' });
  assert.equal(refreshes, 1); assert.deepEqual(bodies, [body, body]); assert.deepEqual(keys, ['same-id', 'same-id']);
});

test('workflow structured error is displayed without mock fallback', async () => {
  const client = createApiClient(async () => json({ error: { code: 'CONFLICT', message: 'requestId conflict' } }, 409));
  await assert.rejects(client.request('/workflows', { gateway: true }), (error: unknown) => error instanceof ApiError && error.message === 'requestId conflict');
});

test('login keeps tokens in memory and sends CSRF and cookie credentials', async () => {
  let options: RequestInit | undefined;
  const client = createApiClient(async (_input, init) => { options = init; return json(session()); });
  await client.login(user.email, 'fake-password');
  assert.equal(options?.credentials, 'include');
  assert.equal(new Headers(options?.headers).get('X-CSRF-Protection'), '1');
  assert.equal(client.getSession()?.accessToken, 'access');
});

test('simultaneous 401 requests share one refresh and retry once', async () => {
  let refreshCount = 0;
  let originalCalls = 0;
  const client = createApiClient(async (input, options) => {
    if (String(input).endsWith('/login')) return json(session('old'));
    if (String(input).endsWith('/session')) {
      refreshCount++;
      await new Promise((resolve) => setTimeout(resolve, 10));
      return json(session('new'));
    }
    originalCalls++;
    return new Headers(options?.headers).get('Authorization') === 'Bearer new' ? json(user) : json({ error: 'expired' }, 401);
  });
  await client.login(user.email, 'fake');
  await Promise.all([1, 2, 3].map(() => client.request('/profile', { authenticated: true })));
  assert.equal(refreshCount, 1);
  assert.equal(originalCalls, 6);
});

test('second 401 clears session and does not create a refresh loop', async () => {
  let refreshCount = 0;
  const client = createApiClient(async (input) => {
    if (String(input).endsWith('/login')) return json(session());
    if (String(input).endsWith('/session')) { refreshCount++; return json(session('new')); }
    return json({ error: 'forbidden' }, 401);
  });
  await client.login(user.email, 'fake');
  await assert.rejects(client.request('/profile', { authenticated: true }), (error: unknown) => error instanceof ApiError && error.status === 401);
  assert.equal(refreshCount, 1);
  assert.equal(client.getSession(), null);
});

test('logout clears client state even when server is unavailable', async () => {
  const client = createApiClient(async (input) => {
    if (String(input).endsWith('/login')) return json(session());
    throw new Error('network');
  });
  await client.login(user.email, 'fake');
  await assert.rejects(client.logout());
  assert.equal(client.getSession(), null);
});

test('pending refresh cannot resurrect a logged-out session', async () => {
  let finish: (() => void) | undefined;
  const client = createApiClient(async (input) => {
    if (String(input).endsWith('/session')) { await new Promise<void>((resolve) => { finish = resolve; }); return json(session()); }
    return json({ message: 'out' });
  });
  const task = client.refresh();
  await client.logout();
  finish?.();
  await assert.rejects(task);
  assert.equal(client.getSession(), null);
});

test('wrong account after refresh does not retry original request', async () => {
  let profileCount = 0;
  const client = createApiClient(async (input) => {
    if (String(input).endsWith('/login')) return json(session());
    if (String(input).endsWith('/session')) return json({ ...session('new'), user: { ...user, id: 'other-user' } });
    profileCount++;
    return json({ error: 'expired' }, 401);
  });
  await client.login(user.email, 'fake');
  await assert.rejects(client.request('/profile', { authenticated: true }));
  assert.equal(profileCount, 1);
});

test('malformed session payload is rejected', async () => {
  const client = createApiClient(async () => json({ accessToken: 'access', user }));
  await assert.rejects(client.login(user.email, 'fake'));
  assert.equal(client.getSession(), null);
});

test('non-idempotent password operation never auto retries', async () => {
  let count = 0;
  const client = createApiClient(async (input) => {
    if (String(input).endsWith('/login')) return json(session());
    count++;
    return json({ error: 'expired' }, 401);
  });
  await client.login(user.email, 'fake');
  await assert.rejects(client.request('/profile/password', { method: 'PUT', authenticated: true, retry: false }));
  assert.equal(count, 1);
});
