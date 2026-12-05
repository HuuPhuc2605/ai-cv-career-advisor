import { test, expect } from '@playwright/test';

test('slow extraction continues the same job and never uploads or starts AI again', async ({ page }) => {
  let uploads = 0, workflows = 0, completed = false;
  await page.route('**/auth/session', route => route.fulfill({ json: { accessToken: 'test', expiresIn: 3600,
    user: { id: 'fake', email: 'fake@example.com', fullName: 'Fake' } } }));
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (route.request().method() === 'POST' && path === '/api/documents') { uploads++; return route.fulfill({ status: 201, json: { cvId: 'cv_test' } }); }
    if (path === '/api/workflows') { workflows++; return route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } }); }
    if (path === '/api/workflows/task_test') return route.fulfill({ json: { data: { currentState: 'PARSING' } } });
    if (path === '/api/documents/cv_test') return route.fulfill({ json: { taskId: 'task_test', state: completed ? 'COMPLETED' : 'RUNNING',
      result: completed ? { extractedData: { skills: ['Python'] } } : null } });
    return route.fulfill({ status: 404, json: {} });
  });
  await page.goto('/');
  await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'fake.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
  await expect(page.getByRole('status')).toContainText('Bạn không cần tải lại tệp', { timeout: 15000 });
  await expect(page.locator('.parser-json')).toHaveCount(0);
  completed = true;
  await expect(page.locator('.parser-json')).toContainText('Python');
  expect(uploads).toBe(1); expect(workflows).toBe(1);
});

test('login, select synthetic PDF, upload, start workflow and show parsed JSON', async ({ page }) => {
  let loggedIn = false, uploads = 0, workflows = 0;
  const session = { accessToken: 'test-token', expiresIn: 3600,
    user: { id: 'synthetic-user', email: 'fake@example.com', fullName: 'Fake User' } };
  await page.route('**/auth/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/auth/login') loggedIn = true;
    await route.fulfill({ status: loggedIn ? 200 : 401, json: loggedIn ? session : { error: 'No session' } });
  });
  await page.route('**/api/**', async (route) => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const request = route.request(); const path = new URL(request.url()).pathname;
    expect(request.headers().authorization).toBe('Bearer test-token');
    if (request.method() === 'POST' && path === '/api/documents') {
      uploads++; expect(request.postDataBuffer()?.toString()).toBe('%PDF-synthetic');
      expect(request.headers()['idempotency-key']).toBeTruthy();
      await route.fulfill({ status: 201, json: { cvId: 'cv_test' } });
    } else if (path === '/api/workflows') {
      workflows++; expect(request.postDataJSON().cvId).toBe('cv_test');
      await route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } });
    } else if (path === '/api/workflows/task_test') {
      await route.fulfill({ json: { data: { currentState: 'MATCHING' } } });
    } else if (path === '/api/documents/cv_test') {
      expect(new URL(request.url()).searchParams.get('taskId')).toBe('task_test');
      await route.fulfill({ json: { taskId: 'task_test', state: 'COMPLETED', result: { extractedData: { skills: ['Python'], projects: [{ name: 'Synthetic project' }] } } } });
    } else await route.fulfill({ status: 404, json: {} });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill('fake@example.com');
  await page.locator('input[name="password"]').fill('fake-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Bắt đầu từ một CV tốt hơn.' })).toBeVisible();
  await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'fake.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
  await expect(page.locator('.parser-json')).toContainText('Synthetic project');
  await expect(page.getByText('Thời gian trích xuất:', { exact: false })).toBeVisible();
  const measures = await page.evaluate(() => performance.getEntriesByType('measure')
    .filter((entry) => entry.name.startsWith('parser-')).map((entry) => entry.name));
  expect(measures).toContain('parser-upload-to-json');
  expect(uploads).toBe(1); expect(workflows).toBe(1);
  await expect(page.getByRole('status')).toContainText('Trích xuất hoàn tất');
});

test('authenticated upload error stays visible and does not use fixture results', async ({ page }) => {
  await page.route('**/api/admin/access', route => route.fulfill({json:{role:'user',blocked:false}}));
  await page.route('**/auth/session', (route) => route.fulfill({ json: { accessToken: 'test', expiresIn: 3600, user: { id: 'fake', email: 'fake@example.com', fullName: 'Fake' } } }));
  await page.route('**/api/documents?*', (route) => route.fulfill({ status: 503, json: { detail: 'Document storage unavailable' } }));
  await page.goto('/');
  await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'fake.docx', mimeType: 'application/octet-stream', buffer: Buffer.from('synthetic') });
  await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
  await expect(page.getByRole('alert')).toContainText('Document storage unavailable');
  await expect(page.locator('.parser-json')).toHaveCount(0);
});

test('confirmed failed workflow creates a new request identity without uploading again', async ({ page }) => {
  const identities: string[] = [];
  let uploads = 0;
  await page.route('**/auth/session', (route) => route.fulfill({ json: { accessToken: 'test', expiresIn: 3600,
    user: { id: 'fake', email: 'fake@example.com', fullName: 'Fake' } } }));
  await page.route('**/api/**', async (route) => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const path = new URL(route.request().url()).pathname;
    if (route.request().method() === 'POST' && path === '/api/documents') {
      uploads++; await route.fulfill({ status: 201, json: { cvId: 'cv_test' } });
    } else if (path === '/api/workflows') {
      identities.push(route.request().postDataJSON().requestId);
      await route.fulfill({ status: 201, json: { data: { taskId: `task_${identities.length}` } } });
    } else if (path === '/api/workflows/task_1') {
      await route.fulfill({ json: { data: { currentState: 'FAILED' } } });
    } else if (path === '/api/documents/cv_test') {
      const task = new URL(route.request().url()).searchParams.get('taskId');
      await route.fulfill({ json: { taskId: task, state: task === 'task_1' ? 'PENDING' : 'COMPLETED',
        result: task === 'task_1' ? null : { extractedData: { skills: ['Python'] } } } });
    } else await route.fulfill({ status: 503, json: {} });
  });
  await page.goto('/');
  await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'fake.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
  await page.getByRole('button', { name: 'Tạo lượt trích xuất mới' }).click();
  await expect(page.locator('.parser-json')).toContainText('Python');
  expect(uploads).toBe(1);
  expect(identities).toHaveLength(2);
  expect(identities[1]).not.toBe(identities[0]);
});

test('daily Gemini quota failure is shown immediately without waiting for workflow timeout', async ({ page }) => {
  await page.route('**/auth/session', (route) => route.fulfill({ json: { accessToken: 'test', expiresIn: 3600,
    user: { id: 'fake', email: 'fake@example.com', fullName: 'Fake' } } }));
  await page.route('**/api/**', async (route) => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const path = new URL(route.request().url()).pathname;
    if (route.request().method() === 'POST' && path === '/api/documents') await route.fulfill({ status: 201, json: { cvId: 'cv_test' } });
    else if (path === '/api/workflows') await route.fulfill({ status: 201, json: { data: { taskId: 'task_test' } } });
    else if (path === '/api/documents/cv_test') await route.fulfill({ json: { taskId: 'task_test', state: 'FAILED',
      result: { reason: 'LLM_QUOTA_EXHAUSTED' } } });
    else await route.fulfill({ status: 503, json: {} });
  });
  await page.goto('/');
  await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'fake.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
  await expect(page.getByRole('alert')).toContainText('hết hạn mức theo ngày');
  await expect(page.locator('.parser-json')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Tạo lượt trích xuất mới' })).toBeEnabled();
});
