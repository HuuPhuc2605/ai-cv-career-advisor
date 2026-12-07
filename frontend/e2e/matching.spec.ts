import { test, expect, type Page } from '@playwright/test';
import { resolve } from 'node:path';

const cvText = 'Built Python APIs. Worked with React.';
const jdText = 'Python required. 3 years React experience. SQL required.';
const document = (role: string) => ({ documentType: role, language: 'en', schemaVersion: '2.0', skills: ['Python', 'React'],
  education: [], experience: [], projects: [], warnings: [], evidence: [], responsibilities: [],
  sourceSegments: [...(role === 'jd' ? [{ sourceId: 'jd-blank', text: '' }] : []), { sourceId: `${role}-source`, text: role === 'cv' ? cvText : jdText }],
  requirements: role === 'jd' ? ['Python', '3 years React experience', 'SQL'].map(description => ({ description, evidence: [{ sourceId: 'jd-source', quote: jdText }] })) : [] });
const career = { referenceId: 'ref_backend', careerId: 'backend', title: 'Backend Intern', version: 1, language: 'en',
  sourceKind: 'catalog', sourceUri: 'https://example.invalid/career', collectedAt: '2026-10-14T00:00:00Z' };
const result = { score: 31.25, scoreVersion: 'condition-evidence-v3', categoryScores: { skills: 50, experience: 0 }, mandatoryGaps: ['r2', 'r3'], warnings: ['Điểm theo rubric baseline.'],
  requirements: ['Python', '3 years React experience', 'SQL'].map((description, i) => ({ id: `r${i + 1}`, description, category: i === 1 ? 'experience' : 'skills',
    mandatory: true, outcome: i === 0 ? 'met' : i === 1 ? 'partial' : 'not_evidenced', points: i === 0 ? 1 : 0,
    reason: i === 0 ? 'CV nêu trực tiếp Python.' : 'Cần bổ sung bằng chứng thật.', evidence: i < 2 ? [{ sourceId: 'cv-source', quote: i === 0 ? 'Built Python APIs.' : 'Worked with React.' }] : [],
    jdEvidence: [{ sourceId: 'jd-source', quote: jdText }] })) };
// Rubric v3.1 result: explanations for each gap and for an inferred met.
const explained = { ...result, scoreVersion: 'condition-evidence-v3.1', requirements: result.requirements.map((r, i) => ({ ...r,
  mandatory: i !== 2, gap: [null, 'years_short', 'not_found'][i], gapDetail: [null, 'CV không nêu số năm, yêu cầu 3 năm', null][i],
  basis: i === 0 ? 'implied' : null, basisDetail: i === 0 ? 'Django ⇒ Python' : null,
  evidenceKind: i < 2 ? 'verified' : null })).concat([{ ...result.requirements[1], id: 'r4', description: 'software anomalies required',
  mandatory: false, outcome: 'partial', gap: null, gapDetail: null, basis: null, basisDetail: null, evidenceKind: 'related',
  reason: 'Điều kiện chưa được xác minh đầy đủ.' }]) };

async function setup(page: Page, options: { empty?: boolean; quotaJd?: boolean; revisionError?: boolean; createError?: boolean; workflowFailed?: boolean; largeResult?: boolean; explainedResult?: boolean; careerTitles?: string[] } = {}) {
  const calls = { matches: [] as Record<string, unknown>[], revisions: [] as Record<string, unknown>[], uploads: [] as string[], chats: [] as Record<string, unknown>[] };
  let chat: Record<string, unknown> | null = null;
  let input: Record<string, unknown> = {}, revisionFailure = Boolean(options.revisionError), creationFailure = Boolean(options.createError);
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic-token', expiresIn: 3600, user: { id: 'synthetic-user', email: 'sample@example.invalid', fullName: 'Ứng viên thử' } } }));
  await page.route('**/api/**', async route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const request = route.request(); const url = new URL(request.url()); const path = url.pathname;
    expect(request.headers().authorization).toBe('Bearer synthetic-token');
    if (path === '/api/careers') return route.fulfill({ json: options.empty ? [] : options.careerTitles
      ? options.careerTitles.map((title, i) => ({ ...career, title, referenceId: `ref_${i}` })) : [career] });
    if (request.method() === 'POST' && path === '/api/documents') {
      const role = url.searchParams.get('documentType') || 'cv'; calls.uploads.push(role);
      return route.fulfill({ status: 201, json: { cvId: `doc_${role}` } });
    }
    if (path === '/api/workflows') return route.fulfill({ status: 201, json: { data: { taskId: 'parse_' + String(request.postDataJSON().cvId) } } });
    if (path.startsWith('/api/workflows/parse_')) return route.fulfill({ json: { data: { currentState: options.workflowFailed ? 'FAILED' : 'PARSING' } } });
    if (/^\/api\/documents\/doc_(cv|jd)$/.test(path)) {
      if (options.workflowFailed) return route.fulfill({ status: 404, json: { detail: 'No parser job' } });
      const role = path.endsWith('jd') ? 'jd' : 'cv';
      return route.fulfill({ json: { taskId: `parse_doc_${role}`, jobId: `job_${role}`, state: options.quotaJd && role === 'jd' ? 'FAILED' : 'COMPLETED',
        result: options.quotaJd && role === 'jd' ? { reason: 'LLM_QUOTA_EXHAUSTED' } : { extractedData: document(role) } } });
    }
    if (path.endsWith('/revisions')) {
      const body = request.postDataJSON(); calls.revisions.push(body);
      if (revisionFailure) { revisionFailure = false; return route.fulfill({ status: 503, json: { detail: 'Lưu chưa được xác nhận' } }); }
      return route.fulfill({ status: 201, json: { revisionId: `rev_${body.data.documentType}_${body.requestId}` } });
    }
    if (path.endsWith('/confirm')) return route.fulfill({ json: { revisionId: path.split('/').at(-2), confirmed: true } });
    if (path === '/api/workflows/matches') {
      input = request.postDataJSON(); calls.matches.push(input);
      if (creationFailure) { creationFailure = false; return route.fulfill({ status: 503, json: { message: 'Kết nối bị gián đoạn' } }); }
      return route.fulfill({ status: 201, json: { data: { taskId: 'match_task' } } });
    }
    if (path === '/api/matches/match_task') return route.fulfill({ json: { taskId: 'match_task', state: 'COMPLETED', superseded: false,
      mode: input.jdRevisionId ? 'specific_jd' : 'career_reference', cvRevisionId: input.cvRevisionId, jdRevisionId: input.jdRevisionId || null,
      referenceId: input.referenceId || null, errorCode: null, result: options.largeResult ? { ...result,
        requirements: Array.from({ length: 12 }, (_, i) => ({ ...result.requirements[i % 3], id: `r${i + 1}` })) } : options.explainedResult ? explained : result } });
    if (path === '/api/chat/sessions' && request.method() === 'POST') {
      chat = { ...request.postDataJSON(), created_at: '2026-12-06T00:00:00Z' }; calls.chats.push(chat);
      return route.fulfill({ status: 201, json: chat });
    }
    if (path === '/api/chat/sessions') return route.fulfill({ json: { items: chat ? [chat] : [] } });
    if (chat && path === `/api/chat/sessions/${String(chat.id)}`) return route.fulfill({ json: { session: chat, turns: [] } });
    return route.fulfill({ status: 404, json: { detail: 'Not found' } });
  });
  await page.goto('/');
  await expect(page.locator('.workspace-header')).toBeVisible();
  const menu = page.getByRole('button', { name: 'Mở menu', exact: true });
  if (await menu.isVisible()) await menu.click();
  await page.locator('nav[aria-label]').getByRole('button').first().click();
  return calls;
}
async function extract(page: Page, role: 'CV' | 'JD') {
  await page.getByLabel(`Chọn ${role} để đối chiếu`, { exact: true }).first().setInputFiles({ name: `${role}.pdf`, mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('region', { name: role === 'CV' ? 'CV của bạn' : 'JD tuyển dụng', exact: true }).getByRole('button', { name: `Trích xuất ${role}`, exact: true }).click();
  await expect(page.getByRole('button', { name: `Xác nhận nội dung ${role}`, exact: true })).toBeVisible();
}
async function confirm(page: Page, role: 'CV' | 'JD') {
  await page.getByRole('button', { name: `Xác nhận nội dung ${role}`, exact: true }).click();
  await expect(page.getByRole('button', { name: `${role} đã xác nhận`, exact: true })).toBeDisabled();
}

test('career flow confirms CV, uses approved reference and starts a fresh comparison from document selection', async ({ page }) => {
  const calls = await setup(page);
  await extract(page, 'CV'); await confirm(page, 'CV');
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' })).toBeVisible();
  await expect(page.getByText('Built Python APIs.', { exact: true })).toBeVisible();
  expect(calls.matches[0].referenceId).toBe(career.referenceId); expect(calls.matches[0].jdRevisionId).toBeUndefined();
  await page.getByRole('button', { name: 'Tạo lượt đối chiếu mới', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' })).toHaveCount(0);
  await expect(page.getByLabel('Chọn CV để đối chiếu', { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel('Nghề mục tiêu', { exact: true })).toHaveValue('');
  await expect(page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true })).toBeDisabled();
  expect(calls.matches).toHaveLength(1);
});

test('v3.1 results explain gaps and inferences and list unmet mandatory requirements first', async ({ page }) => {
  await setup(page, { explainedResult: true });
  await extract(page, 'CV'); await confirm(page, 'CV');
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  const cards = page.locator('.match-requirement');
  await expect(cards).toHaveCount(4);
  await expect(cards.locator('h3')).toHaveText(['3 years React experience', 'SQL', 'software anomalies required', 'Python']);
  await expect(cards.nth(0).locator('.match-evidence h4')).toHaveText('Dẫn chứng trong CV');
  await expect(cards.nth(2).locator('.match-evidence h4')).toHaveText('Đoạn có thể liên quan (chưa xác minh)');
  await expect(cards.nth(2).getByText('đây không phải bằng chứng đáp ứng', { exact: false })).toBeVisible();
  await expect(cards.nth(0).locator('.match-gap')).toHaveText('Chưa đủ số năm: CV không nêu số năm, yêu cầu 3 năm');
  await expect(cards.nth(1).locator('.match-gap')).toHaveCount(0); // the empty-evidence caption already says it
  await expect(cards.nth(3).locator('.match-basis')).toHaveText('Suy ra từ CV: Django ⇒ Python');
  await expect(page.getByText('Hệ thống chưa hỗ trợ xác minh đầy đủ điều kiện này. Cần kiểm tra thủ công.')).toHaveCount(0);
  await expect(page.getByText('Chỉ tiêu chí có bằng chứng đáp ứng mới được cộng điểm.', { exact: false })).toBeVisible();
  const directory = resolve('..', '.local/ui-review/matching');
  await cards.nth(0).scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${directory}/explained-light.png`, fullPage: true });
  await page.getByRole('button', { name: 'Chế độ tối', exact: true }).click();
  await page.screenshot({ path: `${directory}/explained-dark.png`, fullPage: true });
});

test('an unmet requirement opens an Advisor chat bound to the matching task with a draft question', async ({ page }) => {
  const calls = await setup(page, { explainedResult: true });
  await extract(page, 'CV'); await confirm(page, 'CV');
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  const cards = page.locator('.match-requirement');
  await expect(page.locator('.match-summary')).toHaveText('1/4 yêu cầu có bằng chứng đáp ứng · 2 yêu cầu bắt buộc còn thiếu');
  await expect(cards.nth(3).getByRole('button', { name: 'Hỏi Tư vấn AI cách bổ sung' })).toHaveCount(0); // met
  await cards.nth(0).getByRole('button', { name: 'Hỏi Tư vấn AI cách bổ sung' }).click();
  await expect.poll(() => calls.chats.length).toBe(1);
  expect(calls.chats[0]).toMatchObject({ title: 'Bổ sung: 3 years React experience', context: { kind: 'matching', taskId: 'match_task' } });
  const draft = page.getByRole('textbox').last();
  await expect(draft).toHaveValue(/Yêu cầu "3 years React experience".*"Chưa đủ số năm: CV không nêu số năm, yêu cầu 3 năm".*kinh nghiệm thật/);
  expect(calls.chats.length).toBe(1); // the draft is not sent automatically
});

test('skills retain typed newlines and are normalized only when saved', async ({ page }) => {
  const calls = await setup(page);
  await extract(page, 'CV');
  const skills = page.getByLabel('Kỹ năng trong CV', { exact: true });
  await skills.fill('Python');
  await skills.press('End'); await skills.press('Enter');
  await skills.pressSequentially('Docker');
  await expect(skills).toHaveValue('Python\nDocker');
  await confirm(page, 'CV');
  expect((calls.revisions[0].data as { skills: string[] }).skills).toEqual(['Python', 'Docker']);
});

test('career picker translates titles, searches both languages and keeps the selected reference', async ({ page }) => {
  const calls = await setup(page, { careerTitles: ['data engineer', 'software tester', 'web developer', 'New catalog role'] });
  const select = page.getByLabel('Nghề mục tiêu', { exact: true });
  const search = page.getByRole('searchbox', { name: 'Tìm nghề', exact: true });
  await expect(select.locator('option')).toHaveText(['Chọn nghề mục tiêu', 'Chuyên viên kiểm thử phần mềm', 'Kỹ sư dữ liệu', 'Lập trình viên web', 'New catalog role']);
  await search.fill('du lieu');
  await expect(page.getByRole('listbox', { name: 'Nghề phù hợp' }).getByRole('option', { name: /Kỹ sư dữ liệu/ })).toBeVisible();
  await expect(select.locator('option')).toHaveText(['Chọn nghề mục tiêu', 'Kỹ sư dữ liệu']);
  await search.fill('data engineer');
  await select.selectOption('ref_0');
  await expect(search).toHaveValue('');
  await search.fill('khong co nghe nay');
  await expect(page.getByText('Không tìm thấy nghề. Thử từ khóa khác.', { exact: true })).toBeVisible();
  await expect(select).toHaveValue('ref_0');
  await search.fill('kiểm thử');
  await expect(select.locator('option')).toHaveText(['Chọn nghề mục tiêu', 'Kỹ sư dữ liệu', 'Chuyên viên kiểm thử phần mềm']);
  await search.fill('');
  await extract(page, 'CV'); await confirm(page, 'CV');
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' }).getByRole('heading', { name: 'Kỹ sư dữ liệu', exact: true })).toBeVisible();
  expect(calls.matches[0].referenceId).toBe('ref_0');
});

test('long matching results expand in groups and reset when filtered', async ({ page }) => {
  await setup(page, { largeResult: true });
  await extract(page, 'CV');
  await expect(page.getByText('Chưa có thông tin được trích xuất ở mục này.').first()).toHaveCount(0);
  await page.getByText('Kinh nghiệm (0) · Xem và chỉnh sửa', { exact: true }).click();
  await expect(page.getByText('Chưa có thông tin được trích xuất ở mục này.')).toBeVisible();
  await confirm(page, 'CV');
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.locator('.match-requirement')).toHaveCount(5);
  await page.getByRole('button', { name: 'Xem thêm 5 yêu cầu', exact: true }).click();
  await expect(page.locator('.match-requirement')).toHaveCount(10);
  await page.getByLabel('Lọc kết quả').selectOption('met');
  await expect(page.locator('.match-requirement')).toHaveCount(4);
  await page.getByLabel('Lọc kết quả').selectOption('all');
  await expect(page.locator('.match-requirement')).toHaveCount(5);
});

test('failed workflow without a parser job stops polling and allows extraction retry', async ({ page }) => {
  await setup(page, { workflowFailed: true });
  await page.getByLabel('Chọn CV để đối chiếu', { exact: true }).first().setInputFiles({ name: 'CV.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('region', { name: 'CV của bạn', exact: true }).getByRole('button', { name: 'Trích xuất CV', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'Workflow đã dừng' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'CV của bạn', exact: true }).getByRole('button', { name: 'Trích xuất lại CV', exact: true })).toBeEnabled();
});

for (const width of [1440, 390]) test(`JD flow validates both revisions and renders evidence in light/dark at ${width}px`, async ({ page }) => {
  await page.setViewportSize({ width, height: 1000 });
  const calls = await setup(page, { empty: true });
  await extract(page, 'CV'); await confirm(page, 'CV');
  await extract(page, 'JD');
  await expect(page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true })).toBeDisabled();
  await confirm(page, 'JD');
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' })).toBeVisible();
  expect(calls.matches[0].jdRevisionId).toBeTruthy(); expect(calls.matches[0].referenceId).toBeUndefined();
  expect(calls.uploads).toEqual(['cv', 'jd']);
  const directory = resolve('..', '.local/ui-review/matching');
  await page.screenshot({ path: `${directory}/${width}-jd-light.png`, fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Chế độ tối', exact: true }).click();
  await page.screenshot({ path: `${directory}/${width}-jd-dark.png`, fullPage: true });
  await page.getByLabel('Lọc kết quả').selectOption('not_evidenced');
  await expect(page.locator('.match-requirement')).toHaveCount(1);
});

test('empty catalog blocks career flow; invalid or failed JD never falls back implicitly', async ({ page }) => {
  await setup(page, { empty: true, quotaJd: true });
  await extract(page, 'CV'); await confirm(page, 'CV');
  await expect(page.getByText('Chưa có nghề đã duyệt trong danh mục', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true })).toBeDisabled();
  await page.getByLabel('Chọn JD để đối chiếu', { exact: true }).first().setInputFiles({ name: 'JD.txt', mimeType: 'text/plain', buffer: Buffer.from('synthetic') });
  await expect(page.getByRole('heading', { name: 'JD bạn cung cấp', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true })).toBeDisabled();
  await page.getByLabel('Chọn JD để đối chiếu', { exact: true }).first().setInputFiles({ name: 'JD.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Trích xuất JD', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'Gemini đã hết hạn mức' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'JD bạn cung cấp', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Bỏ JD', exact: true }).click();
  await expect(page.getByText('Chưa có nghề đã duyệt trong danh mục', { exact: true })).toBeVisible();
});

test('unknown revision commit and matching creation reuse identities when retrying', async ({ page }) => {
  const calls = await setup(page, { revisionError: true, createError: true });
  await extract(page, 'CV');
  await page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true }).click();
  await expect(page.getByLabel('Kỹ năng trong CV')).toBeDisabled();
  await confirm(page, 'CV');
  expect(calls.revisions[0].requestId).toBe(calls.revisions[1].requestId);
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'Kết nối bị gián đoạn' })).toBeVisible();
  await page.getByRole('button', { name: 'Tiếp tục lượt đối chiếu', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu' })).toBeVisible();
  expect(calls.matches[0].requestId).toBe(calls.matches[1].requestId);
});
