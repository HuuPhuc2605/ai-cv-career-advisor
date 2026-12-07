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
    const text = 'Python, FastAPI, SQL, Docker';
    await page.route('**/api/**', async (route) => {
      const pathname = new URL(route.request().url()).pathname;
      if (pathname === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
      if (pathname === '/api/careers') return route.fulfill({ json: [] });
      if (pathname === '/api/documents') return route.fulfill({ status: 201, json: { cvId: 'cv_ui' } });
      if (pathname === '/api/workflows') return route.fulfill({ status: 201, json: { data: { taskId: 'task_ui' } } });
      if (pathname === '/api/documents/cv_ui') {
        await new Promise((done) => setTimeout(done, 900));
        return route.fulfill({ json: { taskId: 'task_ui', jobId: 'job_ui', state: 'COMPLETED',
          result: { extractedData: { documentType: 'cv', language: 'vi', schemaVersion: '2.0', skills: ['Python', 'FastAPI', 'SQL', 'Docker'],
            education: [{ school: 'Đại học Ví dụ', degree: 'Công nghệ thông tin', year: 2025 }],
            experience: [{ company: 'Example Labs', role: 'Backend Intern', description: 'Xây dựng API quản lý công việc.' }],
            projects: [{ name: 'Task Board', description: 'Ứng dụng quản lý công việc.', technologies: ['Python', 'SQL'] }],
            warnings: [], evidence: [], responsibilities: [], requirements: [], sourceSegments: [{ sourceId: 'page-1', text }] } } } });
      }
      return route.fulfill({ json: { data: { currentState: 'MATCHING' } } });
    });
    const directory = resolve('..', '.local', 'ui-review', process.env.UI_REVIEW_LABEL || 'after');
    const cv = page.getByRole('region', { name: 'CV của bạn', exact: true });
    const extract = cv.getByRole('button', { name: 'Trích xuất CV', exact: true });
    await page.goto('/');
    await expect(cv).toBeVisible();
    expect(await page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().bottom)).toBeLessThan(0);
    await page.locator('.skip-link').focus();
    await expect(page.locator('.skip-link')).toBeFocused();
    await expect.poll(() => page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().top)).toBeGreaterThanOrEqual(0);
    await page.locator('.skip-link').evaluate((element) => (element as HTMLElement).blur());
    await expect.poll(() => page.locator('.skip-link').evaluate((element) => element.getBoundingClientRect().bottom)).toBeLessThan(0);
    await page.screenshot({ path: `${directory}/${width}-initial.png`, fullPage: true });
    await cv.getByLabel('Chọn CV để đối chiếu', { exact: true }).setInputFiles({ name: 'CV_Backend.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
    await page.screenshot({ path: `${directory}/${width}-selected.png`, fullPage: true });
    await extract.click();
    if (process.env.UI_REVIEW_LABEL !== 'before') await page.screenshot({ path: `${directory}/${width}-processing.png`, fullPage: true });
    await expect(cv.getByRole('status')).toContainText('Trích xuất hoàn tất');
    const review = page.getByRole('region', { name: 'Kiểm tra CV', exact: true });
    await expect(review.getByRole('textbox', { name: 'Kỹ năng trong CV' })).toHaveValue(/Python[\s\S]*Docker/);
    await page.screenshot({ path: `${directory}/${width}-result.png`, fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.getByRole('button', { name: 'Chế độ tối' }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.screenshot({ path: `${directory}/${width}-dark.png`, fullPage: true });
    await cv.getByRole('button', { name: 'Bỏ CV', exact: true }).click();
    await expect(review).toHaveCount(0);
    await expect(extract).toHaveCount(0);
    await cv.getByLabel('Chọn CV để đối chiếu', { exact: true }).setInputFiles({ name: 'wrong.txt', mimeType: 'text/plain', buffer: Buffer.from('synthetic') });
    await expect(cv.getByRole('alert')).toBeVisible();
    await expect(extract).toHaveCount(0);
    await page.screenshot({ path: `${directory}/${width}-invalid.png`, fullPage: true });
  });
}
