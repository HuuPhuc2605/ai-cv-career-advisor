import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

const cvItems = [{ revisionId: 'rev-1', filename: 'cv-backend.pdf', createdAt: '2026-12-01T00:00:00Z' }];
const jobItems = [{ id: 'job-1', state: 'COMPLETED', created_at: '2026-12-03T00:00:00Z', cv_revision_id: 'rev-1' }];
const q1 = 'Trong repo org/shop, vì sao bạn dùng Redis làm cache cho Booking?';
const q2 = 'Bạn xử lý khi cache Redis hết hạn (TTL) như thế nào?';

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) {
  test(`mock interview asks, scores and summarises ${width} ${theme}`, async ({ page }) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width, height: 950 });
    await page.addInitScript(theme => { localStorage.setItem('cviva-theme', theme); }, theme);
    // No recording in this browser: the interview room falls back to typed answers.
    await page.addInitScript(() => { delete (window as unknown as { MediaRecorder?: unknown }).MediaRecorder; });
    let created: { context?: unknown } | null = null;
    const questions: string[] = [];
    const listModes: string[] = [];
    await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
      user: { id: 'interview-owner', email: 'interview@example.invalid', fullName: 'Minh Anh' } } }));
    await page.route('**/api/**', route => {
      const req = route.request(), url = new URL(req.url()), path = url.pathname;
      if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
      if (path === '/api/chat/contexts') return route.fulfill({ json: { items: url.searchParams.get('kind') === 'cv' ? cvItems : [] } });
      if (path === '/api/github/jobs') return route.fulfill({ json: { items: jobItems } });
      if (/^\/api\/github\/jobs\/[^/]+\/status$/.test(path)) return route.fulfill({ json: { id: 'job-1', state: 'COMPLETED', usable: true, repos: [] } });
      if (path === '/api/chat/sessions' && req.method() === 'GET') {
        listModes.push(url.searchParams.get('mode') || '');
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/chat/sessions' && req.method() === 'POST') {
        created = req.postDataJSON();
        return route.fulfill({ status: 201, json: { ...created, created_at: '2026-12-10T00:00:00Z',
          context: { ...(created!.context as object), consentVersion: 1 } } });
      }
      if (path.endsWith('/messages')) {
        const body = req.postDataJSON(); questions.push(body.question);
        const first = questions.length === 1, last = questions.length === 4;
        const blocks = first ? [{ kind: 'advice', text: 'Chào bạn, mình bắt đầu nhé.', citations: [] },
          { kind: 'question', text: q1, citations: ['gh:gh1:8:app:redis'] }]
          : last ? [{ kind: 'advice', text: 'Tổng kết: bạn giải thích rõ vai trò cache; cần luyện thêm về TTL.', citations: [] }]
          : [{ kind: 'advice', text: 'Bạn nêu đúng ý giảm tải DB, còn thiếu chiến lược làm mới cache.', citations: [] },
            { kind: 'question', text: questions.length === 2 ? q2 : 'Bạn kiểm thử phần cache này ra sao?', citations: [] }];
        const interview = first ? { step: 'ask', total: 3, final: false, questionNumber: 1, answeredQuestion: null, score: null, focus: 'applied' }
          : last ? { step: 'evaluate_and_finish', total: 3, final: true, questionNumber: null, answeredQuestion: 3, score: 4 }
          : { step: 'evaluate_and_ask', total: 3, final: false, questionNumber: questions.length, answeredQuestion: questions.length - 1, score: 3 };
        return route.fulfill({ json: { id: questions.length, request_id: body.requestId, question: body.question, language: body.language,
          state: 'COMPLETED', error_code: null, reply: { superseded: false, blocks, interview,
            sources: { 'gh:gh1:8:app:redis': { kind: 'github', text: 'Repository org/shop: redis applied for cache in: Booking' } },
            steps: first ? [{ tool: 'get_project_evidence', source: 'gh1', ok: true, sources: 3, label: 'org/shop' }] : [] } } });
      }
      return route.fulfill({ json: { items: [], nextCursor: null } });
    });
    await page.goto('/');
    if (width < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
    await page.getByRole('button', { name: 'Luyện tập phỏng vấn', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Luyện tập phỏng vấn kỹ thuật' })).toBeVisible();
    const start = page.getByRole('button', { name: 'Chọn ít nhất 1 CV để bắt đầu' });
    await expect(start).toBeDisabled(); // a CV is required
    await page.getByRole('checkbox', { name: /cv-backend\.pdf/ }).check();
    await page.getByRole('checkbox', { name: /Phân tích GitHub/ }).check();
    await page.getByLabel('Số câu hỏi').selectOption('3');
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `interview-setup-${width}-${theme}.png`), fullPage: true });
    await page.getByRole('button', { name: 'Bắt đầu phỏng vấn', exact: true }).click();
    await expect(page.getByText(q1)).toBeVisible();
    expect((created as unknown as { context: unknown }).context).toEqual({ kind: 'agent', interview: { questionCount: 3 },
      sources: { cvRevisionIds: ['rev-1'], taskIds: [], githubJobIds: ['job-1'] } });
    expect(questions[0]).toBe('Bắt đầu phỏng vấn thử');
    await expect(page.locator('.advisor-interview-question')).toHaveText('Câu hỏi 1/3 · Ứng dụng trong dự án');
    await expect(page.locator('.advisor-toolbar-title span').filter({ hasText: 'Câu hỏi 1/3' })).toBeVisible();
    const answer = page.getByLabel('Câu trả lời của bạn');
    await expect(answer).toHaveAttribute('placeholder', 'Nhập câu trả lời của bạn…');
    for (const text of ['Để giảm tải cho MySQL khi xem tour.', 'Đặt TTL và xóa key khi cập nhật.', 'Viết test cho service cache.']) {
      await answer.fill(text);
      await answer.press('Enter');
      await expect.poll(() => questions.at(-1)).toBe(text);
    }
    await expect(page.locator('.advisor-interview-question').nth(1)).toHaveText('Câu hỏi 2/3');
    // The score sits right under the answer it grades.
    const score1 = page.getByRole('note', { name: 'Điểm câu trả lời câu 1: 3 trên 5, Đạt' });
    await expect(score1).toBeVisible();
    await expect(score1).toContainText('Điểm câu 1');
    expect(await score1.evaluate(el => el.previousElementSibling?.textContent)).toContain('Để giảm tải cho MySQL khi xem tour.');
    await expect(page.getByRole('note', { name: /Điểm câu trả lời câu 3: 4 trên 5, Tốt/ })).toBeVisible();
    await expect(page.getByText('Tổng kết buổi phỏng vấn')).toBeVisible();
    await expect(page.locator('.advisor-interview-final .interview-chip')).toHaveText(['câu 1: 3/5', 'câu 2: 3/5', 'câu 3: 4/5']);
    await expect(page.getByLabel('Câu hỏi thêm về buổi phỏng vấn')).toHaveAttribute('placeholder', 'Hỏi thêm về buổi phỏng vấn…');
    await expect(page.getByRole('region', { name: 'Phòng phỏng vấn' })).toHaveCount(0);
    await expect(page.getByText('Đã tổng kết', { exact: true })).toBeVisible();
    expect(listModes).toContain('interview');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `interview-${width}-${theme}.png`), fullPage: true });
  });
}

test('a slow agent turn (over the 20 s default request timeout) is still received', async ({ page }) => {
  test.setTimeout(90_000);
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'slow-owner', email: 'slow@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', async route => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/contexts') return route.fulfill({ json: { items: url.searchParams.get('kind') === 'cv' ? cvItems : [] } });
    if (path === '/api/chat/sessions' && req.method() === 'POST') {
      const created = req.postDataJSON();
      return route.fulfill({ status: 201, json: { ...created, created_at: '2026-12-10T00:00:00Z', context: { ...created.context, consentVersion: 1 } } });
    }
    if (path.endsWith('/messages')) {
      const body = req.postDataJSON();
      await new Promise(resolve => setTimeout(resolve, 22_000));
      return route.fulfill({ json: { id: 1, request_id: body.requestId, question: body.question, language: body.language, state: 'COMPLETED',
        error_code: null, reply: { superseded: false, sources: {}, steps: [], blocks: [{ kind: 'question', text: q1, citations: [] }],
          interview: { step: 'ask', total: 3, final: false, questionNumber: 1, answeredQuestion: null, score: null } } } });
    }
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Luyện tập phỏng vấn', exact: true }).click();
  await page.getByRole('checkbox', { name: /cv-backend\.pdf/ }).check();
  await page.getByRole('button', { name: 'Bắt đầu phỏng vấn', exact: true }).click();
  await expect(page.getByText(q1)).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText('Không kết nối được máy chủ', { exact: false })).toHaveCount(0);
});

test('Tư vấn AI lists chats only and no longer offers the mock interview', async ({ page }) => {
  const listModes: string[] = [];
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'chat-owner', email: 'chat@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/sessions' && req.method() === 'GET') listModes.push(url.searchParams.get('mode') || '');
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Lịch sử tư vấn AI', exact: true }).click();
  await page.getByRole('tab', { name: 'Tư vấn AI', exact: true }).click();
  await page.getByText('Ngữ cảnh: Tư vấn chung', { exact: true }).click();
  const options = await page.getByLabel('Ngữ cảnh', { exact: true }).locator('option').allTextContents();
  expect(options).not.toContain('Phỏng vấn thử');
  expect(options).toContain('Agent tự tra dữ liệu');
  await expect.poll(() => listModes).toContain('chat');
  expect(listModes).not.toContain('');
});
