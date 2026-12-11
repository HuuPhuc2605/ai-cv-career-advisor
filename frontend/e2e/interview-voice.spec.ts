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
const voice = { requestId: null, saved: true,
  metrics: { wordCount: 11, fillerCount: 1, fillers: { 'ờ': 1 }, repeatCount: 0, durationSeconds: 7.4, speakingSeconds: 5.2, pauseCount: 1,
    longestPauseSeconds: 1.3, wordsPerMinute: 178, pace: { label: 'fast', low: 120, high: 170 } },
  delivery: { tone: { label: 'hesitant', reason: 'Có khoảng lặng trước khi vào ý chính.' }, clarity: 4, fluency: 3,
    structure: { label: 'direct', note: 'Nêu mục đích dùng RabbitMQ ngay câu đầu.' }, vaguePhrases: [],
    tips: ['Bỏ "ờ" ở đầu câu, nói thẳng kết luận.', 'Thêm một ví dụ về lỗi khi xử lý message.'],
    rewrite: 'Em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.' } };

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
    // A speaking level that rises and falls but never drops to silence, so there are no pauses.
    class FakeAudioContext {
      createAnalyser() { return { fftSize: 1024, getFloatTimeDomainData: (a: Float32Array) => a.fill(0.04 + 0.12 * Math.abs(Math.sin(performance.now() / 180))) }; }
      createMediaStreamSource() { return { connect: () => undefined }; }
      close() { return Promise.resolve(); }
    }
    w.AudioContext = FakeAudioContext;
  }, deny);
}

async function openInterview(page: Page, transcription: (body: Buffer | null, type: string, url: URL) => { status: number; json: unknown }) {
  const sent: { question: string; requestId: string }[] = [];
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'voice-owner', email: 'voice@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/sessions' && req.method() === 'GET') return route.fulfill({ json: { items: [session] } });
    if (path === `/api/chat/sessions/${session.id}` && req.method() === 'GET') return route.fulfill({ json: { session, turns: [firstTurn] } });
    if (path.endsWith('/transcriptions')) return route.fulfill(transcription(req.postDataBuffer(), req.headers()['content-type'] || '', url));
    if (path.endsWith('/messages')) {
      const body = req.postDataJSON(); sent.push({ question: body.question, requestId: body.requestId });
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
    const uploads: { size: number; type: string; query: Record<string, string> }[] = [];
    const sent = await openInterview(page, (body, type, url) => {
      uploads.push({ size: body?.length ?? 0, type, query: Object.fromEntries(url.searchParams) });
      return { status: 200, json: { text: spoken, language: 'vi', voice: { ...voice, requestId: url.searchParams.get('requestId') } } };
    });
    await expect(page.getByText('Ghi âm được gửi Google Gemini để chép lời, không được lưu.', { exact: false })).toBeVisible();
    await page.getByRole('button', { name: 'Trả lời bằng giọng nói' }).click();
    await expect(page.getByText(/Đang ghi âm 0:0\d \/ 2:00/)).toBeVisible();
    await page.waitForTimeout(1300); // long enough for the browser timing to be sent
    // The wave and the mic follow the measured level: bars rise above the flat 12% and differ over time.
    const bars = page.locator('.interview-voice-wave > span');
    await expect(bars).toHaveCount(24);
    const heights = await bars.evaluateAll(els => els.map(el => parseFloat((el as HTMLElement).style.height)));
    expect(Math.max(...heights.slice(-8))).toBeGreaterThan(40);
    expect(new Set(heights.slice(-8)).size).toBeGreaterThan(1);
    expect(await page.locator('.interview-voice-mic').evaluate(el => Number((el as HTMLElement).style.getPropertyValue('--level')))).toBeGreaterThan(0.3);
    await page.mouse.move(0, 0); // show the controls without the hover state of the button just pressed
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `interview-voice-recording-${width}.png`) });
    await page.getByRole('button', { name: 'Dừng và chép lời' }).click();
    const answer = page.getByLabel('Câu trả lời của bạn');
    await expect(answer).toHaveValue(spoken);
    expect(uploads).toHaveLength(1);
    const { query } = uploads[0];
    expect(uploads[0].size).toBe(4096); expect(uploads[0].type).toBe('audio/webm'); expect(query.language).toBe('vi');
    expect(query.requestId).toMatch(/^[0-9a-f-]{36}$/);
    expect(Number(query.durationMs)).toBeGreaterThanOrEqual(1000);
    expect(Number(query.speakingMs)).toBeGreaterThan(0); expect(query.pauses).toBe('0'); expect(query.longestPauseMs).toBe('0');
    expect(await page.evaluate(() => (window as unknown as { __micStopped: number }).__micStopped)).toBe(1);
    // The transcript is only a draft: the candidate fixes it before sending.
    await answer.fill(`${spoken} Có dùng dead letter queue.`);
    await page.getByRole('button', { name: 'Gửi câu trả lời' }).click();
    await expect(page.getByRole('note', { name: 'Điểm câu trả lời câu 1: 4 trên 5, Tốt' })).toBeVisible();
    // The answer turn reuses the requestId of its recording, so the analysis stays with it after reloads.
    expect(sent).toEqual([{ question: `${spoken} Có dùng dead letter queue.`, requestId: query.requestId }]);
    const card = page.getByRole('region', { name: 'Cách trình bày' });
    // Speed is judged from the measured number, in words per minute.
    await expect(card).toContainText(/Tốc độ nói\s*178 từ\/phút · Hơi nhanh \(dễ nghe: 120–170\)/);
    await expect(card).toContainText(/Ngắt quãng\s*1 \(dài nhất 1,3 giây\)/);
    await expect(card).toContainText(/Từ đệm\s*1 \("ờ" ×1\)/);
    await expect(card).toContainText(/Độ trôi chảy\s*3\/5/);
    await expect(card).toContainText('Giọng điệu: Ngập ngừng.');
    await expect(card.getByRole('listitem')).toHaveCount(2);
    await card.getByText('Bản nói gọn hơn').click();
    await expect(card.getByText('Em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.', { exact: true })).toBeVisible();
    await page.mouse.move(0, 0);
    await card.scrollIntoViewIfNeeded();
    await page.screenshot({ path: resolve('..', '.local', 'advisor', 'screenshots', `interview-voice-feedback-${width}.png`) });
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

test('a saved voice analysis comes back with its turn and the summary shows the fluency trend', async ({ page }) => {
  const answer = (n: number, fluency: number, final = false) => ({ id: n + 1, request_id: `00000000-0000-4000-8000-0000000000c${n}`,
    question: `Câu trả lời ${n}`, language: 'vi', state: 'COMPLETED', error_code: null,
    voice: { metrics: { wordCount: 30, fillerCount: 0, fillers: {}, repeatCount: 0 }, delivery: { ...voice.delivery, fluency } },
    reply: { superseded: false, sources: {}, steps: [], blocks: [{ kind: 'advice', text: final ? 'Tổng kết.' : 'Tốt.', citations: [] },
      ...(final ? [] : [{ kind: 'question', text: `Câu hỏi ${n + 1}?`, citations: [] }])],
      interview: final ? { step: 'evaluate_and_finish', total: 3, final: true, questionNumber: null, answeredQuestion: n, score: 4 }
        : { step: 'evaluate_and_ask', total: 3, final: false, questionNumber: n + 1, answeredQuestion: n, score: 3 } } });
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'voice-owner', email: 'voice@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/sessions') return route.fulfill({ json: { items: [session] } });
    if (path === `/api/chat/sessions/${session.id}`) return route.fulfill({ json: { session, turns: [firstTurn, answer(1, 2), answer(2, 3), answer(3, 4, true)] } });
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Luyện tập phỏng vấn', exact: true }).click();
  await page.getByRole('button', { name: 'Các buổi phỏng vấn' }).click();
  await page.getByRole('button', { name: /PV backend/ }).click();
  await expect(page.getByRole('region', { name: 'Cách trình bày' })).toHaveCount(3);
  // Without browser timing only the transcript numbers are shown.
  await expect(page.getByRole('region', { name: 'Cách trình bày' }).first()).not.toContainText('Tốc độ nói');
  await expect(page.getByText('Độ trôi chảy khi nói: câu 1: 2/5 → câu 2: 3/5 → câu 3: 4/5')).toBeVisible();
});
