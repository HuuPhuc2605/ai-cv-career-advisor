import { test, expect, type Page } from '@playwright/test';
import { resolve } from 'node:path';

const session = { id: '00000000-0000-4000-8000-0000000000a1', title: 'PV backend', created_at: '2026-12-11T00:00:00Z',
  context: { kind: 'agent', consentVersion: 1, interview: { questionCount: 3 }, sources: { cvRevisionIds: ['rev-1'], taskIds: [], githubJobIds: [] } } };
const cvItems = [{ revisionId: 'rev-1', filename: 'cv-backend.pdf', createdAt: '2026-12-01T00:00:00Z' }];
const question = 'Trong dự án org/shop, bạn đã ứng dụng RabbitMQ như thế nào?';
const nextQuestion = 'Bạn xử lý message lỗi ra sao?';
const firstTurn = (requestId: string) => ({ id: 1, request_id: requestId, question: 'Bắt đầu phỏng vấn thử', language: 'vi',
  state: 'COMPLETED', error_code: null, reply: { superseded: false, sources: {}, steps: [],
    blocks: [{ kind: 'question', text: question, citations: [] }],
    interview: { step: 'ask', total: 3, final: false, questionNumber: 1, answeredQuestion: null, score: null, focus: 'applied' } } });
const savedTurnId = '00000000-0000-4000-8000-0000000000b1';
const spoken = 'Ờ, em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.';
const voice = { requestId: null, saved: true,
  metrics: { wordCount: 11, fillerCount: 1, fillers: { 'ờ': 1 }, repeatCount: 0, durationSeconds: 7.4, speakingSeconds: 5.2, pauseCount: 1,
    longestPauseSeconds: 1.3, wordsPerMinute: 178, pace: { label: 'fast', low: 120, high: 170 } },
  delivery: { tone: { label: 'hesitant', reason: 'Có khoảng lặng trước khi vào ý chính.' }, clarity: 4, fluency: 3,
    structure: { label: 'direct', note: 'Nêu mục đích dùng RabbitMQ ngay câu đầu.' }, vaguePhrases: [],
    tips: ['Bỏ "ờ" ở đầu câu, nói thẳng kết luận.', 'Thêm một ví dụ về lỗi khi xử lý message.'],
    rewrite: 'Em dùng RabbitMQ để xử lý đơn hàng bất đồng bộ.' } };
// 0.1 s of silence: a real WAV, so the page decodes what the server would send.
const wav = (() => {
  const pcm = Buffer.alloc(4800), head = Buffer.alloc(44);
  head.write('RIFF', 0); head.writeUInt32LE(36 + pcm.length, 4); head.write('WAVEfmt ', 8); head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20); head.writeUInt16LE(1, 22); head.writeUInt32LE(24000, 24); head.writeUInt32LE(48000, 28);
  head.writeUInt16LE(2, 32); head.writeUInt16LE(16, 34); head.write('data', 36); head.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([head, pcm]).toString('base64');
})();

/**
 * Fake microphone, MediaRecorder, audio playback and browser voice: the recording is 4 KB of synthetic bytes, never a
 * real voice; "playing" a question just ends after 300 ms and is counted.
 */
async function fakeDevices(page: Page, { deny = false, browserVoice = false } = {}) {
  await page.addInitScript(({ deny, browserVoice }) => {
    const w = window as unknown as Record<string, unknown>;
    w.__micStopped = 0; w.__played = 0; w.__browserSpoke = [];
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
    HTMLMediaElement.prototype.play = function play(this: HTMLMediaElement) {
      w.__played = Number(w.__played) + 1;
      setTimeout(() => this.dispatchEvent(new Event('ended')), 300);
      return Promise.resolve();
    };
    const synth = {
      getVoices: () => browserVoice ? [{ lang: 'vi-VN', name: 'Giọng Việt' }] : [],
      speak: (u: { text: string; onend?: () => void }) => { (w.__browserSpoke as string[]).push(u.text); setTimeout(() => u.onend?.(), 200); },
      cancel: () => undefined, addEventListener: () => undefined, removeEventListener: () => undefined,
    };
    Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: synth });
    w.SpeechSynthesisUtterance = class { text: string; voice: unknown; lang = ''; rate = 1; onend: (() => void) | null = null; onerror: (() => void) | null = null;
      constructor(text: string) { this.text = text; } };
  }, { deny, browserVoice });
}

type Api = { speech: string[]; sent: { question: string; requestId: string }[]; uploads: { size: number; type: string; query: Record<string, string> }[] };

async function mockApi(page: Page, { speechStatus = 200, transcription }: { speechStatus?: number;
  transcription: (url: URL) => { status: number; json: unknown } }): Promise<Api> {
  const api: Api = { speech: [], sent: [], uploads: [] };
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'voice-owner', email: 'voice@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', route => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/chat/contexts') return route.fulfill({ json: { items: url.searchParams.get('kind') === 'cv' ? cvItems : [] } });
    if (path === '/api/chat/sessions' && req.method() === 'GET') return route.fulfill({ json: { items: [session] } });
    if (path === '/api/chat/sessions' && req.method() === 'POST') return route.fulfill({ status: 201, json: { ...session, id: req.postDataJSON().id } });
    if (/^\/api\/chat\/sessions\/[0-9a-f-]{36}$/.test(path)) return route.fulfill({ json: { session, turns: [firstTurn(savedTurnId)] } });
    if (path.endsWith('/speech')) {
      api.speech.push(req.postDataJSON().requestId);
      return route.fulfill(speechStatus === 200 ? { json: { mime: 'audio/wav', audio: wav } } : { status: speechStatus, json: { detail: 'Chưa đọc được câu hỏi bằng giọng Gemini.' } });
    }
    if (path.endsWith('/transcriptions')) {
      api.uploads.push({ size: req.postDataBuffer()?.length ?? 0, type: req.headers()['content-type'] || '', query: Object.fromEntries(url.searchParams) });
      return route.fulfill(transcription(url));
    }
    if (path.endsWith('/messages')) {
      const body = req.postDataJSON();
      if (body.question === 'Bắt đầu phỏng vấn thử') return route.fulfill({ json: firstTurn(body.requestId) });
      api.sent.push({ question: body.question, requestId: body.requestId });
      return route.fulfill({ json: { id: 2, request_id: body.requestId, question: body.question, language: 'vi', state: 'COMPLETED', error_code: null,
        reply: { superseded: false, sources: {}, steps: [], blocks: [{ kind: 'advice', text: 'Bạn nêu đúng luồng bất đồng bộ.', citations: [] },
          { kind: 'question', text: nextQuestion, citations: [] }],
          interview: { step: 'evaluate_and_ask', total: 3, final: false, questionNumber: 2, answeredQuestion: 1, score: 4, focus: 'concept' } } } });
    }
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  return api;
}

async function openScreen(page: Page) {
  await page.goto('/');
  if ((page.viewportSize()?.width ?? 1440) < 800) await page.getByRole('button', { name: 'Mở menu' }).click();
  await page.getByRole('button', { name: 'Luyện tập phỏng vấn', exact: true }).click();
}

async function openSaved(page: Page) {
  await openScreen(page);
  await page.getByRole('button', { name: 'Các buổi phỏng vấn' }).click();
  await page.getByRole('button', { name: /PV backend/ }).click();
  await expect(page.getByText(question)).toBeVisible();
}

const shot = (name: string) => resolve('..', '.local', 'advisor', 'screenshots', `${name}.png`);

for (const width of [1440, 390]) for (const theme of ['light', 'dark']) {
  test(`starting reads the question aloud, gives a minute to prepare, then records and sends by itself ${width} ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.addInitScript(theme => { localStorage.setItem('cviva-theme', theme); }, theme);
    await fakeDevices(page);
    const api = await mockApi(page, { transcription: url => ({ status: 200, json: { text: spoken, language: 'vi', voice: { ...voice, requestId: url.searchParams.get('requestId') } } }) });
    await openScreen(page);
    await expect(page.getByRole('heading', { name: 'Luyện tập phỏng vấn kỹ thuật' })).toBeVisible();
    await expect(page.getByText('1 phút chuẩn bị', { exact: true })).toBeVisible();
    await page.getByRole('checkbox', { name: /cv-backend\.pdf/ }).check();
    await page.mouse.move(0, 0);
    await page.screenshot({ path: shot(`interview-stage-setup-${width}-${theme}`), fullPage: true });
    await page.getByRole('button', { name: 'Bắt đầu phỏng vấn', exact: true }).click();
    await expect(page.getByText(question)).toBeVisible();
    // The microphone is asked for once at the start and released at once.
    expect(await page.evaluate(() => (window as unknown as { __micStopped: number }).__micStopped)).toBe(1);
    const stage = page.getByRole('region', { name: 'Phòng phỏng vấn' });
    await expect(stage).toContainText('Câu hỏi 1/3 · Ứng dụng trong dự án');
    // No chat box while interviewing.
    await expect(page.locator('.advisor-composer')).toHaveCount(0);
    await expect(page.getByRole('textbox')).toHaveCount(0);
    // The new question is read aloud by itself, then the minute to prepare starts.
    await expect.poll(() => api.speech.length).toBe(1);
    expect(await page.evaluate(() => (window as unknown as { __played: number }).__played)).toBe(1);
    const answerNow = stage.getByRole('button', { name: 'Trả lời ngay' });
    await expect(answerNow).toBeVisible();
    await expect(stage.getByRole('timer')).toHaveText(/^(1:00|0:5\d)$/);
    await expect(stage.getByRole('button', { name: 'Nghe lại câu hỏi' })).toBeVisible();
    await page.mouse.move(0, 0);
    await page.screenshot({ path: shot(`interview-stage-prepare-${width}-${theme}`) });
    await answerNow.click();
    const stop = stage.getByRole('button', { name: 'Dừng và gửi câu trả lời' });
    await expect(stop).toBeVisible();
    await page.waitForTimeout(1300); // long enough for the browser timing to be sent
    // The wave follows the measured level: bars rise above the flat 12% and differ over time.
    const bars = stage.locator('.interview-voice-wave > span');
    await expect(bars).toHaveCount(24);
    const heights = await bars.evaluateAll(els => els.map(el => parseFloat((el as HTMLElement).style.height)));
    expect(Math.max(...heights.slice(-8))).toBeGreaterThan(40);
    expect(new Set(heights.slice(-8)).size).toBeGreaterThan(1);
    // The large mic is at least 84 px wide (the "bigger microphone" ask) and swells with the level.
    const core = stage.locator('.interview-orb-core');
    expect((await core.boundingBox())!.width).toBeGreaterThanOrEqual(84);
    expect(await core.evaluate(el => Number((el as HTMLElement).style.getPropertyValue('--level')))).toBeGreaterThan(0.3);
    await page.mouse.move(0, 0);
    await page.screenshot({ path: shot(`interview-stage-recording-${width}-${theme}`) });
    await stop.click();
    // Stopping sends the transcript as the answer, with the requestId of its recording.
    await expect(page.getByRole('note', { name: 'Điểm câu trả lời câu 1: 4 trên 5, Tốt' })).toBeVisible();
    expect(api.uploads).toHaveLength(1);
    const { query } = api.uploads[0];
    expect(api.uploads[0].size).toBe(4096); expect(api.uploads[0].type).toBe('audio/webm'); expect(query.language).toBe('vi');
    expect(Number(query.durationMs)).toBeGreaterThanOrEqual(1000);
    expect(api.sent).toEqual([{ question: spoken, requestId: query.requestId }]);
    expect(await page.evaluate(() => (window as unknown as { __micStopped: number }).__micStopped)).toBe(2);
    const card = page.getByRole('region', { name: 'Cách trình bày' });
    await expect(card).toContainText(/Tốc độ nói\s*178 từ\/phút · Hơi nhanh \(dễ nghe: 120–170\)/);
    await expect(card).toContainText(/Từ đệm\s*1 \("ờ" ×1\)/);
    // The next question is read aloud by itself as well.
    await expect(stage).toContainText('Câu hỏi 2/3 · Kiến thức công nghệ');
    await expect.poll(() => api.speech.length).toBe(2);
    await expect(stage.getByRole('button', { name: 'Trả lời ngay' })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.mouse.move(0, 0);
    await card.scrollIntoViewIfNeeded();
    await page.screenshot({ path: shot(`interview-stage-feedback-${width}-${theme}`) });
  });
}

test('recording starts by itself when the minute to prepare runs out', async ({ page }) => {
  await page.clock.install();
  await fakeDevices(page);
  const api = await mockApi(page, { transcription: () => ({ status: 200, json: { text: spoken, language: 'vi', voice } }) });
  await openSaved(page);
  // An opened interview waits for a click before reading.
  const stage = page.getByRole('region', { name: 'Phòng phỏng vấn' });
  await stage.getByRole('button', { name: 'Nghe câu hỏi và bắt đầu' }).click();
  await expect(stage.getByRole('button', { name: 'Trả lời ngay' })).toBeVisible();
  expect(api.speech).toEqual([savedTurnId]);
  await page.clock.fastForward(30_000);
  await expect(stage.getByRole('timer')).toHaveText(/^0:(29|30|31)$/);
  await page.clock.fastForward(31_000);
  await expect(stage.getByRole('button', { name: 'Dừng và gửi câu trả lời' })).toBeVisible();
});

test('the browser voice reads the question when the Gemini voice is unavailable', async ({ page }) => {
  await fakeDevices(page, { browserVoice: true });
  const api = await mockApi(page, { speechStatus: 503, transcription: () => ({ status: 200, json: { text: spoken } }) });
  await openSaved(page);
  await page.getByRole('button', { name: 'Nghe câu hỏi và bắt đầu' }).click();
  await expect(page.getByRole('button', { name: 'Trả lời ngay' })).toBeVisible();
  expect(api.speech).toHaveLength(1);
  expect(await page.evaluate(() => (window as unknown as { __browserSpoke: string[] }).__browserSpoke)).toEqual([`Câu hỏi 1. ${question}`]);
});

test('a failed transcription sends nothing and offers to record again or type', async ({ page }) => {
  await fakeDevices(page);
  const api = await mockApi(page, { transcription: () => ({ status: 503,
    json: { detail: 'Gemini đang quá tải nên chưa chép lời được. Hãy thử lại sau ít phút hoặc gõ câu trả lời.' } }) });
  await openSaved(page);
  const stage = page.getByRole('region', { name: 'Phòng phỏng vấn' });
  await stage.getByRole('button', { name: 'Nghe câu hỏi và bắt đầu' }).click();
  await stage.getByRole('button', { name: 'Trả lời ngay' }).click();
  // "Ghi âm lại từ đầu" throws the take away: nothing is uploaded for it.
  await stage.getByRole('button', { name: 'Ghi âm lại từ đầu' }).click();
  await expect(stage.getByRole('button', { name: 'Dừng và gửi câu trả lời' })).toBeVisible();
  expect(api.uploads).toHaveLength(0);
  await stage.getByRole('button', { name: 'Dừng và gửi câu trả lời' }).click();
  await expect(stage.getByRole('alert').filter({ hasText: 'Gemini đang quá tải' })).toBeVisible();
  await expect(stage.getByRole('button', { name: 'Ghi âm lại' })).toBeVisible();
  expect(api.uploads).toHaveLength(1);
  expect(api.sent).toHaveLength(0);
  await stage.getByRole('button', { name: 'Gõ câu trả lời' }).click();
  const answer = page.getByLabel('Câu trả lời của bạn');
  await answer.fill('Em dùng queue.');
  await answer.press('Enter');
  await expect.poll(() => api.sent.map(s => s.question)).toEqual(['Em dùng queue.']);
});

test('a denied microphone switches the interview to typed answers', async ({ page }) => {
  await fakeDevices(page, { deny: true });
  await mockApi(page, { transcription: () => ({ status: 200, json: { text: 'x' } }) });
  await openSaved(page);
  await page.getByRole('button', { name: 'Nghe câu hỏi và bắt đầu' }).click();
  await expect(page.getByText('chưa cho phép dùng micro', { exact: false })).toBeVisible();
  await expect(page.getByLabel('Câu trả lời của bạn')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Trả lời ngay' })).toHaveCount(0);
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
    if (path === `/api/chat/sessions/${session.id}`) return route.fulfill({ json: { session, turns: [firstTurn(savedTurnId), answer(1, 2), answer(2, 3), answer(3, 4, true)] } });
    return route.fulfill({ json: { items: [], nextCursor: null } });
  });
  await openSaved(page);
  await expect(page.getByRole('region', { name: 'Cách trình bày' })).toHaveCount(3);
  // Without browser timing only the transcript numbers are shown.
  await expect(page.getByRole('region', { name: 'Cách trình bày' }).first()).not.toContainText('Tốc độ nói');
  await expect(page.getByText('Độ trôi chảy khi nói: câu 1: 2/5 → câu 2: 3/5 → câu 3: 4/5')).toBeVisible();
  // After the summary the interview room closes and the chat box returns for follow-up questions.
  await expect(page.getByRole('region', { name: 'Phòng phỏng vấn' })).toHaveCount(0);
  await expect(page.getByLabel('Câu hỏi thêm về buổi phỏng vấn')).toBeVisible();
});
