import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

const cvItems = [{ revisionId: 'rev-1', filename: 'cv-backend.pdf', createdAt: '2026-12-01T00:00:00Z' }];
const taskItems = [{ taskId: 'task-1', filename: 'cv-backend.pdf', target: 'Backend Intern', createdAt: '2026-12-02T00:00:00Z' }];
const jobItems = [{ id: 'job-1', state: 'COMPLETED', created_at: '2026-12-03T00:00:00Z', cv_revision_id: 'rev-1' },
  { id: 'job-2', state: 'RUNNING', created_at: '2026-12-04T00:00:00Z', cv_revision_id: 'rev-1' },
  { id: 'job-3', state: 'REVIEW', created_at: '2026-12-05T00:00:00Z', cv_revision_id: 'rev-1' }];

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) {
  test(`agent session uses only the chosen sources and shows its steps ${width} ${theme}`, async ({ page }) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width, height: 950 });
    await page.addInitScript(theme => { localStorage.setItem('cviva-theme', theme); }, theme);
    let created: Record<string, unknown> | null = null;
    await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
      user: { id: 'agent-owner', email: 'agent@example.invalid', fullName: 'Minh Anh' } } }));
    await page.route('**/api/**', route => {
      const req = route.request(), url = new URL(req.url()), path = url.pathname;
      if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
      if (path === '/api/chat/contexts') return route.fulfill({ json: { items: url.searchParams.get('kind') === 'cv' ? cvItems : taskItems } });
      if (path === '/api/github/jobs') return route.fulfill({ json: { items: jobItems } });
      // job-3 belongs to an expired/replaced GitHub connection, so the binding would refuse it.
      const status = path.match(/^\/api\/github\/jobs\/([^/]+)\/status$/);
      if (status) return route.fulfill({ json: { id: status[1], state: 'COMPLETED', usable: status[1] === 'job-1', repos: [] } });
      if (path === '/api/chat/sessions' && req.method() === 'POST') {
        created = { ...req.postDataJSON(), created_at: '2026-12-07T00:00:00Z' };
        return route.fulfill({ status: 201, json: { ...created, context: { ...(created.context as object), consentVersion: 1 } } });
      }
      if (path.endsWith('/messages')) {
        const body = req.postDataJSON();
        return route.fulfill({ json: { id: 1, request_id: body.requestId, question: body.question, language: body.language,
          state: 'COMPLETED', error_code: null, reply: { superseded: false,
            sources: { 'match:m1:r1': { kind: 'match', text: '{"description":"Docker","outcome":"missing"}' },
              'gh:gh1:8:app:redis': { kind: 'github', text: 'Repository org/shop: redis applied for cache in: Booking (src/cache.js)' } },
            blocks: [{ kind: 'match_fact', text: 'Bạn còn thiếu Docker cho vị trí Backend Intern.', citations: ['match:m1:r1'] },
              { kind: 'advice', text: 'Repo org/shop đã dùng Redis làm cache cho Booking.', citations: ['gh:gh1:8:app:redis'] }],
            steps: [{ tool: 'get_match_result', source: 'm1', ok: true, sources: 4, label: 'Backend Intern' },
              { tool: 'get_project_evidence', source: 'gh1', ok: true, sources: 3, label: 'org/shop' }] } } });
      }
      return route.fulfill({ json: { items: [], nextCursor: null } });
    });
    await page.goto('/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    if (width < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
    await page.getByRole('button', { name: 'Lịch sử tư vấn AI', exact: true }).click();
    await page.getByRole('tab', { name: 'Tư vấn AI', exact: true }).click();
    await page.getByText('Ngữ cảnh: Tư vấn chung', { exact: true }).click();
    await page.getByLabel('Ngữ cảnh', { exact: true }).selectOption('agent');
    await expect(page.getByText('Agent chỉ đọc các nguồn đã chọn', { exact: false })).toBeVisible();
    const question = page.getByLabel('Câu hỏi của bạn');
    await question.fill('Tôi còn thiếu gì cho Backend và repo nào chứng minh được?');
    const send = page.getByRole('button', { name: 'Gửi câu hỏi', exact: true });
    await expect(send).toBeDisabled(); // no source chosen yet
    // Only finished analyses on the live GitHub connection can be chosen.
    await expect(page.getByRole('checkbox')).toHaveCount(3);
    await expect(page.getByText('1 phân tích GitHub bị ẩn', { exact: false })).toBeVisible();
    const box = await page.getByRole('checkbox').first().boundingBox();
    expect(box && box.width <= 24 && box.height <= 24).toBeTruthy();
    await page.getByRole('checkbox', { name: /Backend Intern/ }).check();
    await page.getByRole('checkbox', { name: /Phân tích GitHub/ }).check();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await send.click();
    await expect(page.getByText('Repo org/shop đã dùng Redis làm cache cho Booking.')).toBeVisible();
    expect((created as unknown as { context: unknown }).context).toEqual({ kind: 'agent',
      sources: { cvRevisionIds: [], taskIds: ['task-1'], githubJobIds: ['job-1'] } });
    await page.getByText('Các bước agent đã làm (2)').click();
    await expect(page.getByText('Đã xem kết quả đối chiếu Backend Intern · 4 đoạn dẫn chứng')).toBeVisible();
    await expect(page.getByText('Đã tra bằng chứng repo org/shop · 3 đoạn dẫn chứng')).toBeVisible();
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `agent-${width}-${theme}.png`), fullPage: true });
  });
}
