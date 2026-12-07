import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

test('first message creates chat automatically and Enter respects Shift and IME', async ({ page }) => {
  const questions: string[] = [];
  let creates = 0;
  let session: Record<string, unknown> | null = null;
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'keyboard-owner', email: 'keyboard@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const req = route.request(), path = new URL(req.url()).pathname;
    if (path === '/api/chat/sessions' && req.method() === 'POST') {
      creates++; session = { ...req.postDataJSON(), created_at: '2026-10-17T00:00:00Z' };
      return route.fulfill({ status: 201, json: session });
    }
    if (path.endsWith('/messages')) {
      const body = req.postDataJSON(); questions.push(body.question);
      return route.fulfill({ json: { id: questions.length, request_id: body.requestId, question: body.question,
        language: body.language, state: 'COMPLETED', error_code: null,
        reply: { blocks: [{ kind: 'advice', text: 'Synthetic advice', citations: [] }], sources: {}, superseded: false } } });
    }
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Mở chat tư vấn AI' }).click();
  const input = page.getByLabel('Câu hỏi của bạn');
  await input.fill('How can I prepare for a backend internship?');
  await input.press('Enter');
  await expect.poll(() => questions.length).toBe(1);
  await expect(input).toBeEnabled();
  await input.fill('Mình nên bắt đầu');
  await input.press('Shift+Enter');
  await input.type('từ đâu?');
  expect(questions).toHaveLength(1);
  await input.dispatchEvent('keydown', { key: 'Enter', isComposing: true });
  expect(questions).toHaveLength(1);
  await input.press('Enter');
  await expect.poll(() => questions.length).toBe(2);
  expect(questions[1]).toContain('\n');
  expect(creates).toBe(1);
  await expect(page.getByLabel('Ngôn ngữ phản hồi')).toHaveCount(0);
});

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) {
  test(`floating advisor retains draft and keyboard focus ${width} ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 950 });
    await page.addInitScript(theme => localStorage.setItem('cviva-theme', theme), theme);
    let session: Record<string, unknown> | null = null;
    await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
      user: { id: 'bubble-owner', email: 'bubble@example.invalid', fullName: 'Minh Anh' } } }));
    await page.route('**/api/**', route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
      if (route.request().method() === 'POST' && new URL(route.request().url()).pathname === '/api/chat/sessions') {
        session = { ...route.request().postDataJSON(), created_at: '2026-10-17T00:00:00Z' };
        return route.fulfill({ status: 201, json: session });
      }
      return route.fulfill({ json: { items: [], nextCursor: null } });
    });
    await page.goto('/');
    const launcher = page.getByRole('button', { name: 'Mở chat tư vấn AI', exact: true });
    await launcher.click();
    const dialog = page.getByRole('dialog', { name: 'CVision AI', exact: true });
    await expect(dialog).toBeVisible();
    await dialog.getByLabel('Câu hỏi của bạn').fill('Bản nháp tư vấn của tôi');
    await page.keyboard.press('Escape');
    await expect(dialog).not.toBeVisible();
    await expect(launcher).toBeFocused();
    await launcher.click();
    await expect(dialog.getByLabel('Câu hỏi của bạn')).toHaveValue('Bản nháp tư vấn của tôi');
    const box = await dialog.boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= width).toBeTruthy();
    expect(box && box.y >= 0 && box.y + box.height <= 951).toBeTruthy();
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `bubble-${width}-${theme}.png`), fullPage: true });
    await dialog.getByRole('button', { name: 'Thu gọn chat tư vấn', exact: true }).click();
    await expect(launcher).toBeFocused();
  });
}

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) {
  test(`advisor chat create retry reopen delete ${width} ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 950 });
    await page.addInitScript(theme => { localStorage.setItem('cviva-theme', theme); }, theme);
    let session: Record<string, unknown> | null = null;
    let turn: Record<string, unknown> | null = null;
    let attempts = 0;
    let requestId = '';
    await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
      user: { id: 'advisor-owner', email: 'advisor@example.invalid', fullName: 'Minh Anh' } } }));
    await page.route('**/api/**', async route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
      const req = route.request(), path = new URL(req.url()).pathname;
      if (path === '/api/chat/sessions') {
        if (req.method() === 'POST') {
          session = { ...req.postDataJSON(), created_at: '2026-10-17T00:00:00Z' };
          return route.fulfill({ status: 201, json: session });
        }
        return route.fulfill({ json: { items: session ? [session] : [] } });
      }
      if (path.endsWith('/messages')) {
        const body = req.postDataJSON();
        if (requestId) expect(body.requestId).toBe(requestId);
        requestId = body.requestId;
        turn = { id: 1, request_id: body.requestId, question: body.question, language: body.language,
          state: ++attempts === 1 ? 'FAILED' : 'COMPLETED', error_code: null,
          reply: attempts === 1 ? null : { blocks: [{ kind: 'advice', text: 'Hãy làm một dự án API nhỏ để thực hành.', citations: [] }], sources: {}, superseded: false } };
        return attempts === 1 ? route.fulfill({ status: 503, json: { detail: 'Hãy thử lại cùng lượt.' } }) : route.fulfill({ json: turn });
      }
      if (path.startsWith('/api/chat/sessions/')) {
        if (req.method() === 'DELETE') { session = null; turn = null; return route.fulfill({ json: { deleted: true } }); }
        return route.fulfill({ json: { session, turns: turn ? [turn] : [] } });
      }
      return route.fulfill({ json: { items: [], nextCursor: null } });
    });
    await page.goto('/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    if (width < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
    await page.getByRole('button', { name: 'Lịch sử tư vấn AI', exact: true }).click();
    await page.getByRole('tab', { name: 'Tư vấn AI', exact: true }).click();
    await page.getByText('Ngữ cảnh: Tư vấn chung', { exact: true }).click();
    await page.getByLabel('Tên cuộc chat (tùy chọn)').fill('Hướng Backend');
    await expect(page.getByLabel('Ngôn ngữ phản hồi')).toHaveCount(0);
    await page.getByLabel('Câu hỏi của bạn').fill('Mình nên học gì để làm backend?');
    await page.getByRole('button', { name: 'Gửi câu hỏi', exact: true }).click();
    await expect(page.getByRole('alert')).toContainText('thử lại');
    await page.getByRole('button', { name: 'Thử lại cùng lượt', exact: true }).click();
    await expect(page.getByText('Hãy làm một dự án API nhỏ để thực hành.')).toBeVisible();
    await page.getByRole('button', { name: 'Cuộc chat mới', exact: true }).click();
    await page.getByRole('button', { name: 'Lịch sử hội thoại', exact: true }).click();
    await page.getByRole('button', { name: 'Hướng Backend', exact: true }).click();
    await expect(page.getByText('Hãy làm một dự án API nhỏ để thực hành.')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const dir = resolve('..', '.local', 'advisor', 'screenshots');
    await page.screenshot({ path: resolve(dir, `${width}-${theme}.png`), fullPage: true });
    await page.getByRole('button', { name: 'Xóa cuộc chat', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Mình có thể giúp gì cho bạn?' })).toBeVisible();
  });
}
