import { test, expect, type Page } from '@playwright/test';
import { resolve } from 'node:path';

const session = { id: '00000000-0000-4000-8000-0000000000a1', title: 'PV backend', created_at: '2026-12-11T00:00:00Z',
  context: { kind: 'agent', consentVersion: 1, interview: { questionCount: 3 }, sources: { cvRevisionIds: ['rev-1'], taskIds: [], githubJobIds: [] } } };
const question = 'Trong dự án org/shop, bạn đã ứng dụng RabbitMQ như thế nào?';
const firstTurn = { id: 1, request_id: '00000000-0000-4000-8000-0000000000b1', question: 'Bắt đầu phỏng vấn thử', language: 'vi',
  state: 'COMPLETED', error_code: null, reply: { superseded: false, sources: {}, steps: [],
    blocks: [{ kind: 'question', text: question, citations: [] }],
    interview: { step: 'ask', total: 3, final: false, questionNumber: 1, answeredQuestion: null, score: null, focus: 'applied' } } };
const spoken = 'Ờ, em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.';

/** Fake microphone and MediaRecorder: the recording is 4 KB of synthetic bytes, never a real voice. */
async function fakeMicrophone(page: Page, deny = false) {
  await page.addInitScript(deny => {
    const w = window as unknown as Record<string, unknown>;
    w.__micStopped = 0;
    const getUserMedia = async () => {
      if (deny) throw new DOMException('denied', 'NotAllowedError');
      return { getTracks: () => [{ stop: () => { w.__micStopped = Number(w.__micStopped) + 1; } }] };
    };
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } });
    class FakeRecorder {
      static isTypeSupported(type: string) { return type.startsWith('audio/webm'); }
      state = 'inactive'; mimeType: string;
      ondataavailable: ((event: { data: Blob }) => void) | null = null; onstop: (() => void) | null = null;
      constructor(_stream: unknown, options: { mimeType?: string }) { this.mimeType = options.mimeType || 'audio/webm'; }
      start() { this.state = 'recording'; }
      stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob([new Uint8Array(4096)], { type: this.mimeType }) }); this.onstop?.(); }
    }
    w.MediaRecorder = FakeRecorder;
  }, deny);
}

async function openInterview(page: Page, transcription: (body: Buffer | null, type: string, url: URL) => { status: number; json: unknown }) {
  const sent: string[] = [];
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'voice-owner', email: 'voice@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/sessions' && req.method() === 'GET') return route.fulfill({ json: { items: [session] } });
    if (path === `/api/chat/sessions/${session.id}` && req.method() === 'GET') return route.fulfill({ json: { session, turns: [firstTurn] } });
    if (path.endsWith('/transcriptions')) return route.fulfill(transcription(req.postDataBuffer(), req.headers()['content-type'] || '', url));
    if (path.endsWith('/messages')) {
      const body = req.postDataJSON(); sent.push(body.question);
      return route.fulfill({ json: { id: 2, request_id: body.requestId, question: body.question, language: 'vi', state: 'COMPLETED', error_code: null,
        reply: { superseded: false, sources: {}, steps: [], blocks: [{ kind: 'advice', text: 'Bạn nêu đúng luồng bất đồng bộ.', citations: [] },
          { kind: 'question', text: 'Bạn xử lý message lỗi ra sao?', citations: [] }],
          interview: { step: 'evaluate_and_ask', total: 3, final: false, questionNumber: 2, answeredQuestion: 1, score: 4, focus: 'concept' } } } });
    }
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await page.goto('/');
  if ((page.viewportSize()?.width ?? 1440) < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
  await page.getByRole('button', { name: 'Luyện tập phỏng vấn', exact: true }).click();
  await page.getByRole('button', { name: 'Các buổi phỏng vấn' }).click();
  await page.getByRole('button', { name: /PV backend/ }).click();
  await expect(page.getByText(question)).toBeVisible();
  return sent;
}

for (const width of [1440, 390]) {
  test(`a spoken answer is transcribed, edited and sent ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await fakeMicrophone(page);
    const uploads: { size: number; type: string; language: string | null }[] = [];
    const sent = await openInterview(page, (body, type, url) => {
      uploads.push({ size: body?.length ?? 0, type, language: url.searchParams.get('language') });
      return { status: 200, json: { text: spoken, language: 'vi' } };
    });
    await expect(page.getByText('Ghi âm được gửi Google Gemini để chép lời, không được lưu.', { exact: false })).toBeVisible();
    await page.getByRole('button', { name: 'Trả lời bằng giọng nói' }).click();
    await expect(page.getByText(/Đang ghi âm 0:0\d \/ 2:00/)).toBeVisible();
    await page.mouse.move(0, 0); // show the controls without the hover state of the button just pressed
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `interview-voice-recording-${width}.png`) });
    await page.getByRole('button', { name: 'Dừng và chép lời' }).click();
    const answer = page.getByLabel('Câu trả lời của bạn');
    await expect(answer).toHaveValue(spoken);
    expect(uploads).toEqual([{ size: 4096, type: 'audio/webm', language: 'vi' }]);
    expect(await page.evaluate(() => (window as unknown as { __micStopped: number }).__micStopped)).toBe(1);
    // The transcript is only a draft: the candidate fixes it before sending.
    await answer.fill(`${spoken} Có dùng dead letter queue.`);
    await page.getByRole('button', { name: 'Gửi câu trả lời' }).click();
    await expect(page.getByText('Điểm câu trả lời câu 1:')).toBeVisible();
    expect(sent).toEqual([`${spoken} Có dùng dead letter queue.`]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  });
}

test('cancelling a recording sends nothing and a failed transcription keeps the typed answer', async ({ page }) => {
  await fakeMicrophone(page);
  let calls = 0;
  await openInterview(page, () => { calls++; return { status: 503, json: { detail: 'Gemini đang quá tải nên chưa chép lời được. Hãy thử lại sau ít phút hoặc gõ câu trả lời.' } }; });
  await page.getByRole('button', { name: 'Trả lời bằng giọng nói' }).click();
  await page.getByRole('button', { name: 'Hủy' }).click();
  await expect(page.getByRole('button', { name: 'Trả lời bằng giọng nói' })).toBeVisible();
  expect(calls).toBe(0);
  const answer = page.getByLabel('Câu trả lời của bạn');
  await answer.fill('Em dùng queue.');
  await page.getByRole('button', { name: 'Trả lời bằng giọng nói' }).click();
  await page.getByRole('button', { name: 'Dừng và chép lời' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'Gemini đang quá tải' })).toBeVisible();
  await expect(answer).toHaveValue('Em dùng queue.');
  expect(calls).toBe(1);
});

test('a denied microphone explains how to continue', async ({ page }) => {
  await fakeMicrophone(page, true);
  await openInterview(page, () => ({ status: 200, json: { text: 'x' } }));
  await page.getByRole('button', { name: 'Trả lời bằng giọng nói' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'chưa cho phép dùng micro' })).toBeVisible();
});
