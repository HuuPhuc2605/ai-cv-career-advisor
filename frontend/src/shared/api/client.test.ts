import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createApiClient, ApiError } from './client.ts';

const user = { id: 'user-1', email: 'fake@example.com', fullName: 'Fake' };
const session = (token = 'access') => ({ accessToken: token, expiresIn: 3600, user });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

test('PDF download authenticates, refreshes once and preserves binary content', async () => {
  let refreshes=0;
  const client=createApiClient(async (input,init)=>{
    if(String(input).endsWith('/login'))return json(session('old'));
    if(String(input).endsWith('/session')){refreshes++;return json(session('new'));}
    assert.equal(String(input),'/api/cv-builder/jobs/job/pdf');
    if(new Headers(init?.headers).get('Authorization')!=='Bearer new')return json({detail:'expired'},401);
    return new Response('%PDF-synthetic',{headers:{'Content-Type':'application/pdf'}});
  });
  await client.login(user.email,'synthetic');
  assert.equal(await (await client.download('/cv-builder/jobs/job/pdf')).text(),'%PDF-synthetic');
  assert.equal(refreshes,1);
});

test('workflow correlation header survives authenticated request and refresh retry', async () => {
  let seen: string[] = [];
  const client=createApiClient(async (input,init)=>{
    if(String(input).endsWith('/login'))return json(session('old'));
    if(String(input).endsWith('/session'))return json(session('new'));
    seen.push(new Headers(init?.headers).get('X-CV-Workflow-ID')||'');
    return new Headers(init?.headers).get('Authorization')==='Bearer new'?json({ok:true}):json({detail:'expired'},401);
  });
  await client.login(user.email,'synthetic');
  await client.request('/cv-builder/jobs/job/status',{authenticated:true,gateway:true,headers:{'X-CV-Workflow-ID':'11111111-1111-4111-8111-111111111111'}});
  assert.deepEqual(seen,['11111111-1111-4111-8111-111111111111','11111111-1111-4111-8111-111111111111']);
});

test('CV design preview retries POST with identical JSON and returns a PDF blob', async () => {
  const bodies: unknown[]=[];
  const client=createApiClient(async(input,init)=>{
    if(String(input).endsWith('/login'))return json(session('old'));
    if(String(input).endsWith('/session'))return json(session('new'));
    assert.equal(init?.method,'POST');bodies.push(init?.body);
    if(new Headers(init?.headers).get('Authorization')!=='Bearer new')return json({detail:'expired'},401);
    return new Response('%PDF-preview',{headers:{'Content-Type':'application/pdf'}});
  });
  await client.login(user.email,'synthetic');
  const body={expectedVersion:3,profile:{accentColor:'#13745B'},sections:[],selections:[]};
  const result=await client.request('/cv-builder/drafts/id/pdf-preview',{method:'POST',body,authenticated:true,gateway:true,binary:true});
  assert.ok(result instanceof Blob);assert.equal(await result.text(),'%PDF-preview');
  assert.deepEqual(bodies,[JSON.stringify(body),JSON.stringify(body)]);
});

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

test('workflow structured error preserves code, requestId and details', async () => {
  const client = createApiClient(async () => new Response(JSON.stringify({ error: { code: 'CONFLICT', message: 'requestId conflict', details: { expected: 3 } }, meta: { requestId: '11111111-1111-4111-8111-111111111111' } }), { status: 409, headers: { 'X-Request-Id': '22222222-2222-4222-8222-222222222222' } }));
  await assert.rejects(client.request('/workflows', { gateway: true }), (error: unknown) => error instanceof ApiError
    && error.message === 'requestId conflict'
    && error.code === 'CONFLICT'
    && error.requestId === '11111111-1111-4111-8111-111111111111'
    && JSON.stringify(error.details) === JSON.stringify({ expected: 3 }));
});

test('request correlation is generated once and reused for refresh retry', async () => {
  const ids: string[] = [];
  const client = createApiClient(async (input, init) => {
    if (String(input).endsWith('/login')) return json(session('old'));
    if (String(input).endsWith('/session')) return json(session('new'));
    ids.push(new Headers(init?.headers).get('X-Request-Id') || '');
    return ids.length === 1 ? json({ error: 'expired' }, 401) : json(user);
  });
  await client.login(user.email, 'fake');
  await client.request('/profile', { authenticated: true });
  assert.equal(ids.length, 2);
  assert.match(ids[0], /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
  assert.equal(ids[0], ids[1]);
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
