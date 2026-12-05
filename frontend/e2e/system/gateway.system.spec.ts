import { test, expect, type APIRequestContext, type APIResponse } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';

const token = process.env.E2E_ACCESS_TOKEN;
const runMutations = process.env.E2E_RUN_MUTATIONS === '1';
const cvPath = process.env.E2E_CV_PATH;
const jdPath = process.env.E2E_JD_PATH;

function authHeaders(): Record<string, string> {
  return token ? { Authorization: 'Bearer ' + token, 'X-CSRF-Protection': '1' } : {};
}

async function json(response: APIResponse): Promise<Record<string, unknown>> {
  const body = await response.json();
  expect(body).toBeTruthy();
  expect(typeof body).toBe('object');
  return body as Record<string, unknown>;
}

async function expectError(response: APIResponse, statuses: number[]): Promise<void> {
  expect(statuses).toContain(response.status());
  const body = await json(response);
  expect(body).toHaveProperty('error');
}

async function poll(
  request: APIRequestContext,
  path: string,
  predicate: (body: Record<string, unknown>) => boolean,
  timeoutMs = 90_000,
): Promise<Record<string, unknown>> {
  const deadline = Date.now() + timeoutMs;
  let last: Record<string, unknown> = {};
  while (Date.now() < deadline) {
    const response = await request.get(path, { headers: authHeaders() });
    expect(response.ok(), await response.text()).toBeTruthy();
    last = await json(response);
    if (predicate(last)) return last;
    await new Promise((resolve) => setTimeout(resolve, 750));
  }
  throw new Error('Polling timeout for ' + path + ': ' + JSON.stringify(last));
}

test.describe('system gateway contract', () => {
  test('E2E-01 gateway health is public and returns a stable response', async ({ request }) => {
    const response = await request.get('/health');
    expect(response.status()).toBe(200);
    const body = await json(response);
    expect(body.status).toBe('ok');
    expect(body.service).toBe('api-gateway');
    expect(response.headers()['cache-control']).toBe('no-store');
  });

  test('NEG-01 protected routes reject missing and malformed authentication', async ({ request }) => {
    await expectError(await request.get('/api/documents'), [401]);
    await expectError(await request.get('/api/documents', { headers: { Authorization: 'Bearer invalid' } }), [401, 503]);
  });

  test('NEG-02 rejects an untrusted origin', async ({ request }) => {
    const response = await request.post('/auth/login', {
      headers: { Origin: 'https://evil.example.invalid', 'Content-Type': 'application/json' },
      data: { email: 'invalid@example.invalid', password: 'invalid' },
    });
    await expectError(response, [403]);
  });

  test('NEG-11 does not expose internal services through the gateway', async ({ request }) => {
    await expectError(await request.get('/internal/workflows'), [404]);
    await expectError(await request.post('/api/internal/cv-builder/evidence', { headers: authHeaders() }), [404]);
  });

  test('NEG-12 does not proxy an arbitrary upstream path', async ({ request }) => {
    await expectError(await request.get('/api/http://127.0.0.1:3001/health', { headers: authHeaders() }), [404]);
  });

  test('E2E-01 exposes service readiness through admin overview when authenticated', async ({ request }) => {
    test.skip(!token, 'Set E2E_ACCESS_TOKEN to run authenticated system tests.');
    const response = await request.get('/api/admin/overview', { headers: authHeaders() });
    expect([200, 403, 503]).toContain(response.status());
    if (response.ok()) {
      const body = await json(response);
      expect(Array.isArray(body.services)).toBeTruthy();
    }
  });
});

test.describe('authenticated system workflow', () => {
  test.beforeEach(() => {
    test.skip(!token, 'Set E2E_ACCESS_TOKEN to run authenticated system tests.');
  });

  test('E2E-03 authenticated user can list documents and workflows', async ({ request }) => {
    const documents = await request.get('/api/documents', { headers: authHeaders() });
    expect(documents.ok(), await documents.text()).toBeTruthy();
    expect(await json(documents)).toBeTruthy();

    const workflows = await request.get('/api/workflows', { headers: authHeaders() });
    expect(workflows.ok(), await workflows.text()).toBeTruthy();
    expect(await json(workflows)).toBeTruthy();
  });

  test('NEG-03 authenticated user cannot use an arbitrary owner id', async ({ request }) => {
    const response = await request.get('/api/documents/not-owned-by-test-user', { headers: authHeaders() });
    expect([404, 403]).toContain(response.status());
  });

  test('NEG-04 rejects an invalid document without a successful workflow', async ({ request }) => {
    test.skip(!runMutations, 'Set E2E_RUN_MUTATIONS=1 for mutation tests.');
    const response = await request.post('/api/documents?filename=invalid.txt&documentType=cv', {
      headers: { ...authHeaders(), 'Idempotency-Key': randomUUID(), 'X-Document-Name': 'invalid.txt' },
      data: Buffer.from('not a PDF or DOCX'),
    });
    expect([400, 409]).toContain(response.status());
  });

  test('E2E-03 uploads a fixture once for one idempotency key and reaches a terminal state', async ({ request }) => {
    test.skip(!runMutations || !cvPath || !existsSync(cvPath), 'Set E2E_RUN_MUTATIONS=1 and E2E_CV_PATH.');
    const idempotencyKey = randomUUID();
    const file = readFileSync(cvPath!);
    const path = '/api/documents?filename=system-test.pdf&documentType=cv';
    const headers = { ...authHeaders(), 'Idempotency-Key': idempotencyKey, 'X-Document-Name': 'system-test.pdf' };

    const first = await request.post(path, { headers, data: file });
    expect(first.status(), await first.text()).toBe(201);
    const firstBody = await json(first);
    expect(typeof firstBody.cvId).toBe('string');

    const replay = await request.post(path, { headers, data: file });
    expect([200, 201, 409]).toContain(replay.status());
    const replayBody = await json(replay);
    if (replay.ok()) expect(replayBody.cvId).toBe(firstBody.cvId);

    const cvId = String(firstBody.cvId);
    const workflow = await request.post('/api/workflows', {
      headers: authHeaders(),
      data: { cvId, requestId: randomUUID() },
    });
    expect([201, 409]).toContain(workflow.status());
    if (!workflow.ok()) return;
    const workflowBody = await json(workflow);
    const data = (workflowBody.data || workflowBody) as Record<string, unknown>;
    const taskId = String(data.taskId);
    expect(taskId).not.toBe('undefined');
    const result = await poll(request, '/api/workflows/' + taskId, (body) => {
      const value = body.data as Record<string, unknown> | undefined;
      return ['COMPLETED', 'FAILED', 'CANCELLED', 'STOPPED'].includes(String(value?.state || value?.currentState));
    });
    expect(result).toBeTruthy();
  });

  test('NEG-07 does not create a match with two targets or no target', async ({ request }) => {
    test.skip(!runMutations, 'Set E2E_RUN_MUTATIONS=1 for mutation tests.');
    const body = { requestId: randomUUID(), cvRevisionId: 'invalid-revision' };
    const noTarget = await request.post('/api/workflows/matches', { headers: authHeaders(), data: body });
    expect([400, 404, 409]).toContain(noTarget.status());

    const twoTargets = await request.post('/api/workflows/matches', {
      headers: authHeaders(),
      data: { ...body, jdRevisionId: 'jd-revision', referenceId: 'career-reference' },
    });
    expect([400, 404, 409]).toContain(twoTargets.status());
  });

  test('E2E-05 reaches the careers endpoint when JD fixtures are enabled', async ({ request }) => {
    test.skip(!runMutations || !cvPath || !jdPath, 'Set E2E_RUN_MUTATIONS=1, E2E_CV_PATH and E2E_JD_PATH.');
    const response = await request.get('/api/careers', { headers: authHeaders() });
    expect(response.ok(), await response.text()).toBeTruthy();
    expect(await json(response)).toBeTruthy();
  });
});
