import { test, expect, type Page } from '@playwright/test';

// Parser behaviour is exercised through the CV input of the matching workspace,
// which owns upload, extraction polling and retry since the standalone parser
// screen was removed.
const extracted = { documentType: 'cv', language: 'en', schemaVersion: '2.0', skills: ['Python'], education: [], experience: [],
  projects: [{ name: 'Synthetic project' }], warnings: [], evidence: [], responsibilities: [], requirements: [],
  sourceSegments: [{ sourceId: 'cv-source', text: 'Built Python APIs.' }] };
const session = { accessToken: 'test', expiresIn: 3600, user: { id: 'fake', email: 'fake@example.com', fullName: 'Fake' } };
const cvRegion = (page: Page) => page.getByRole('region', { name: 'CV của bạn', exact: true });

async function openWorkspace(page: Page) {
  await page.goto('/');
  await expect(page.locator('.workspace-header')).toBeVisible();
}
async function chooseAndExtract(page: Page, file = { name: 'fake.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') }) {
  await page.getByLabel('Chọn CV để đối chiếu', { exact: true }).first().setInputFiles(file);
  await cvRegion(page).getByRole('button', { name: 'Trích xuất CV', exact: true }).click();
}

test('slow extraction continues the same job and never uploads or starts AI again', async ({ page }) => {
  let uploads = 0, workflows = 0, completed = false;
  await page.route('**/auth/session', route => route.fulfill({ json: session }));
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/careers') return route.fulfill({ json: [] });
    if (route.request().method() === 'POST' && path === '/api/documents') { uploads++; return route.fulfill({ status: 201, json: { cvId: 'cv_test' } }); }
    if (path === '/api/workflows') { workflows++; return route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } }); }
    if (path === '/api/workflows/task_test') return route.fulfill({ json: { data: { currentState: 'PARSING' } } });
    if (path === '/api/documents/cv_test') return route.fulfill({ json: { taskId: 'task_test', state: completed ? 'COMPLETED' : 'RUNNING',
      jobId: completed ? 'job_test' : null, result: completed ? { extractedData: extracted } : null } });
    return route.fulfill({ status: 404, json: {} });
  });
  await openWorkspace(page);
  await chooseAndExtract(page);
  await expect(cvRegion(page).getByText('Bạn không cần tải lại tệp', { exact: false })).toBeVisible({ timeout: 15000 });
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toHaveCount(0);
  completed = true;
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toBeVisible({ timeout: 10000 });
  expect(uploads).toBe(1); expect(workflows).toBe(1);
});

test('login, select synthetic PDF, upload, start workflow and show parsed content', async ({ page }) => {
  let loggedIn = false, uploads = 0, workflows = 0;
  const token = { ...session, accessToken: 'test-token' };
  await page.route('**/auth/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/auth/login') loggedIn = true;
    await route.fulfill({ status: loggedIn ? 200 : 401, json: loggedIn ? token : { error: 'No session' } });
  });
  await page.route('**/api/**', async route => {
    if (new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    const request = route.request(); const path = new URL(request.url()).pathname;
    expect(request.headers().authorization).toBe('Bearer test-token');
    if (path === '/api/careers') return route.fulfill({ json: [] });
    if (request.method() === 'POST' && path === '/api/documents') {
      uploads++; expect(request.postDataBuffer()?.toString()).toBe('%PDF-synthetic');
      expect(request.headers()['idempotency-key']).toBeTruthy();
      return route.fulfill({ status: 201, json: { cvId: 'cv_test' } });
    }
    if (path === '/api/workflows') {
      workflows++; expect(request.postDataJSON().cvId).toBe('cv_test');
      return route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } });
    }
    if (path === '/api/workflows/task_test') return route.fulfill({ json: { data: { currentState: 'MATCHING' } } });
    if (path === '/api/documents/cv_test') {
      expect(new URL(request.url()).searchParams.get('taskId')).toBe('task_test');
      return route.fulfill({ json: { taskId: 'task_test', jobId: 'job_test', state: 'COMPLETED', result: { extractedData: extracted } } });
    }
    return route.fulfill({ status: 404, json: {} });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill('fake@example.com');
  await page.locator('input[name="password"]').fill('fake-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.locator('.workspace-header')).toBeVisible();
  await chooseAndExtract(page);
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toBeVisible();
  await expect(cvRegion(page).getByText('Trích xuất hoàn tất', { exact: false })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Kiểm tra CV', exact: true }).getByRole('textbox', { name: 'Kỹ năng trong CV' })).toHaveValue('Python');
  expect(uploads).toBe(1); expect(workflows).toBe(1);
});

test('authenticated upload error stays visible and does not use fixture results', async ({ page }) => {
  await page.route('**/auth/session', route => route.fulfill({ json: session }));
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/careers') return route.fulfill({ json: [] });
    if (route.request().method() === 'POST' && path === '/api/documents') return route.fulfill({ status: 503, json: { detail: 'Document storage unavailable' } });
    return route.fulfill({ status: 404, json: {} });
  });
  await openWorkspace(page);
  await chooseAndExtract(page);
  await expect(page.getByRole('alert').filter({ hasText: 'Document storage unavailable' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toHaveCount(0);
});

test('confirmed failed workflow creates a new request identity without uploading again', async ({ page }) => {
  const identities: string[] = [];
  let uploads = 0;
  await page.route('**/auth/session', route => route.fulfill({ json: session }));
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/careers') return route.fulfill({ json: [] });
    if (route.request().method() === 'POST' && path === '/api/documents') { uploads++; return route.fulfill({ status: 201, json: { cvId: 'cv_test' } }); }
    if (path === '/api/workflows') {
      identities.push(route.request().postDataJSON().requestId);
      return route.fulfill({ status: 201, json: { data: { taskId: `task_${identities.length}` } } });
    }
    if (path === '/api/workflows/task_1') return route.fulfill({ json: { data: { currentState: 'FAILED' } } });
    if (path === '/api/documents/cv_test') {
      const task = new URL(route.request().url()).searchParams.get('taskId');
      return route.fulfill({ json: { taskId: task, state: task === 'task_1' ? 'PENDING' : 'COMPLETED', jobId: task === 'task_1' ? null : 'job_test',
        result: task === 'task_1' ? null : { extractedData: extracted } } });
    }
    return route.fulfill({ status: 503, json: {} });
  });
  await openWorkspace(page);
  await chooseAndExtract(page);
  await expect(page.getByRole('alert').filter({ hasText: 'Workflow đã dừng' })).toBeVisible();
  await cvRegion(page).getByRole('button', { name: 'Trích xuất lại CV', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toBeVisible();
  expect(uploads).toBe(1);
  expect(identities).toHaveLength(2);
  expect(identities[1]).not.toBe(identities[0]);
});

test('daily Gemini quota failure is shown immediately without waiting for workflow timeout', async ({ page }) => {
  await page.route('**/auth/session', route => route.fulfill({ json: session }));
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/careers') return route.fulfill({ json: [] });
    if (route.request().method() === 'POST' && path === '/api/documents') return route.fulfill({ status: 201, json: { cvId: 'cv_test' } });
    if (path === '/api/workflows') return route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } });
    if (path === '/api/documents/cv_test') return route.fulfill({ json: { taskId: 'task_test', state: 'FAILED', result: { reason: 'LLM_QUOTA_EXHAUSTED' } } });
    return route.fulfill({ status: 503, json: {} });
  });
  await openWorkspace(page);
  const started = Date.now();
  await chooseAndExtract(page);
  await expect(page.getByRole('alert').filter({ hasText: 'Gemini đã hết hạn mức' })).toBeVisible();
  expect(Date.now() - started).toBeLessThan(5000);
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toHaveCount(0);
  await expect(cvRegion(page).getByRole('button', { name: 'Trích xuất lại CV', exact: true })).toBeEnabled();
});
