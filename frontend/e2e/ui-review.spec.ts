import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

for (const width of [1440, 390]) {
  test(`render public landing and login at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route('**/auth/session', (route) => route.fulfill({ status: 401, json: { message: 'No session' } }));
    const directory = resolve('..', '.local', 'ui-review', process.env.UI_REVIEW_LABEL || 'after');
    await page.goto('/');
    await expect(page.locator('.landing-hero')).toBeVisible();
    await page.screenshot({ path: `${directory}/${width}-landing.png`, fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.locator('.landing-hero').getByRole('button', { name: 'Tối ưu CV ngay' }).click();
    await expect(page.locator('.auth-card')).toBeVisible();
    await page.screenshot({ path: `${directory}/${width}-login.png`, fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  });
  test(`render CV workspace and trace upload at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route('**/auth/session', (route) => route.fulfill({ json: { accessToken: 'test', expiresIn: 3600,
      user: { id: 'synthetic-user', email: 'sample@example.com', fullName: 'Minh Anh' } } }));
    await page.route('**/api/**', async (route) => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
      const pathname = new URL(route.request().url()).pathname;
      if (pathname === '/api/documents') await route.fulfill({ status: 201, json: { cvId: 'cv_ui' } });
      else if (pathname === '/api/workflows') await route.fulfill({ status: 201, json: { data: { taskId: 'task_ui' } } });
      else if (pathname === '/api/documents/cv_ui') {
        await new Promise((done) => setTimeout(done, 900));
        await route.fulfill({ json: { taskId: 'task_ui', state: 'COMPLETED',
        result: { extractedData: { skills: ['Python', 'FastAPI', 'SQL', 'Docker'],
          education: [{ school: 'Đại học Ví dụ', degree: 'Công nghệ thông tin', year: 2025 }],
          experience: [{ company: 'Example Labs', role: 'Backend Intern', description: 'Xây dựng API quản lý công việc.' }],
          projects: [{ name: 'Task Board', description: 'Ứng dụng quản lý công việc.', technologies: ['Python', 'SQL'] }],
          language: 'vi', evidence: [{ sourceId: 'page-1', quote: 'Python, FastAPI, SQL, Docker' }] } } } });
      }
      else await route.fulfill({ json: { data: { currentState: 'MATCHING' } } });
    });
    const directory = resolve('..', '.local', 'ui-review', process.env.UI_REVIEW_LABEL || 'after');
    await page.goto('/');
    await expect(page.locator('.live-parser-panel')).toBeVisible();
    expect(await page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().bottom)).toBeLessThan(0);
    await page.locator('.skip-link').focus();
    await expect(page.locator('.skip-link')).toBeFocused();
    await expect.poll(() => page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().top)).toBeGreaterThanOrEqual(0);
    await page.locator('.skip-link').evaluate((element) => (element as HTMLElement).blur());
    await expect.poll(() => page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().bottom)).toBeLessThan(0);
    await page.screenshot({ path: `${directory}/${width}-initial.png`, fullPage: true });
    await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'CV_Backend.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
    await page.screenshot({ path: `${directory}/${width}-selected.png`, fullPage: true });
    await page.getByRole('button', { name: 'Tải lên và trích xuất' }).click();
    if (process.env.UI_REVIEW_LABEL !== 'before') await page.screenshot({ path: `${directory}/${width}-processing.png`, fullPage: true });
    await expect(page.getByRole('status')).toContainText('Trích xuất hoàn tất');
    await page.screenshot({ path: `${directory}/${width}-result.png`, fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.locator('.cv-json-details summary').click();
    await expect(page.getByLabel('Dữ liệu JSON trích xuất')).toBeVisible();
    await page.locator('.cv-json-details summary').click();
    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Tải JSON', exact: true }).click();
    expect((await downloadPromise).suggestedFilename()).toBe('CV_Backend-du-lieu.json');
    await page.getByRole('button', { name: 'Chế độ tối' }).click();
    await expect.poll(() => page.locator('.parser-upload-card').evaluate((element) => getComputedStyle(element).backgroundColor)).toBe('rgb(27, 29, 35)');
    await page.screenshot({ path: `${directory}/${width}-dark.png`, fullPage: true });
    await page.getByRole('button', { name: 'Bỏ tệp đã chọn' }).click();
    await expect(page.locator('.cv-summary')).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Tải lên và trích xuất' })).toBeDisabled();
    await page.getByLabel('Chọn CV', { exact: true }).setInputFiles({ name: 'wrong.txt', mimeType: 'text/plain', buffer: Buffer.from('synthetic') });
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Tải lên và trích xuất' })).toBeDisabled();
    await page.screenshot({ path: `${directory}/${width}-invalid.png`, fullPage: true });
  });
}
