import { test, expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { resolve } from 'node:path';

// GitHub linking lives in "GitHub, CV & Tạo PDF". After OAuth GitHub redirects back with
// `?code=&state=`; the builder finishes the link there (the old comparison page was removed).
type Calls = { callback: unknown[]; link: number; disconnect: string[] };

async function mockApi(page: Page, connected: { value: boolean }, calls: Calls) {
  await page.route('**/auth/**', r => r.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'github-owner', email: 'demo@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', r => {
    const req = r.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return r.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/github/callback') { calls.callback.push(req.postDataJSON()); connected.value = true; return r.fulfill({ json: { connected: true } }); }
    if (path === '/api/github/link') { calls.link++; return r.fulfill({ json: { url: 'https://example.invalid/not-github' } }); }
    if (path === '/api/github/connection' && req.method() === 'DELETE') {
      calls.disconnect.push(url.search); connected.value = false; return r.fulfill({ json: { connected: false } });
    }
    if (path === '/api/github/status') return r.fulfill({ json: { configured: true, connected: connected.value, login: connected.value ? 'demo' : null,
      chatCount: 0, installationUrl: 'https://github.com/apps/cvision-demo/installations/new' } });
    if (path === '/api/github/repositories') return r.fulfill({ json: { items: [{ repositoryId: 8, name: 'synthetic/private-demo', private: true }], limited: false } });
    if (path === '/api/cv-builder/bootstrap') return r.fulfill({ json: { cvs: { items: [] }, jobs: { items: [] }, drafts: { items: [] } } });
    return r.fulfill({ json: { items: [] } });
  });
}

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) test(`github link returns to the builder ${width} ${theme}`, async ({ page }) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width, height: 950 });
  await page.addInitScript(theme => localStorage.setItem('cviva-theme', theme), theme);
  const connected = { value: false }, calls: Calls = { callback: [], link: 0, disconnect: [] };
  await mockApi(page, connected, calls);
  await page.goto('/?code=synthetic-only&state=synthetic-owner-bound-state');
  await expect(page).toHaveURL('http://127.0.0.1:5174/');
  await expect(page.getByText('Đối chiếu GitHub với CV')).toHaveCount(0);
  const connection = page.getByRole('group', { name: 'Kết nối GitHub' });
  await expect(connection).toContainText('Đã liên kết demo');
  expect(calls.callback).toEqual([{ code: 'synthetic-only', state: 'synthetic-owner-bound-state' }]);
  await expect(page.getByText('synthetic/private-demo')).toBeVisible();
  await expect(connection.getByRole('link', { name: 'Cấp quyền thêm repo' })).toHaveAttribute('href', /^https:\/\/github\.com\//);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: resolve('..', '.local', 'github', 'screenshots', `builder-link-${width}-${theme}.png`), fullPage: true });

  // Purge asks first and can be cancelled.
  await connection.getByRole('button', { name: 'Ngắt và xóa dữ liệu GitHub' }).click();
  await page.getByRole('button', { name: 'Hủy' }).click();
  expect(calls.disconnect).toEqual([]);
  await connection.getByRole('button', { name: 'Ngắt và xóa dữ liệu GitHub' }).click();
  await page.getByRole('button', { name: 'Xóa vĩnh viễn' }).click();
  await expect.poll(() => calls.disconnect).toEqual(['?purge=true']);
  await expect(page.getByRole('heading', { name: 'Liên kết GitHub để chọn repo' })).toBeVisible();
});

test('disconnect keeps history and relink refuses a non-GitHub destination', async ({ page }) => {
  const connected = { value: true }, calls: Calls = { callback: [], link: 0, disconnect: [] };
  await mockApi(page, connected, calls);
  await page.goto('/');
  if ((page.viewportSize()?.width ?? 1440) < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
  await page.getByRole('button', { name: 'GitHub, CV & Tạo PDF' }).click();
  const connection = page.getByRole('group', { name: 'Kết nối GitHub' });
  await connection.getByRole('button', { name: 'Ngắt liên kết, giữ lịch sử' }).click();
  await expect.poll(() => calls.disconnect).toEqual(['']);
  await page.getByRole('button', { name: 'Cấp quyền liên kết GitHub' }).click();
  await expect.poll(() => calls.link).toBe(1);
  await expect(page.getByRole('alert').filter({ hasText: 'Địa chỉ liên kết không hợp lệ' })).toBeVisible();
  expect(calls.callback).toEqual([]);
});
