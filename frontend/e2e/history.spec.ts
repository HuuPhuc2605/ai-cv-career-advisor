import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

const time = '2026-10-15T10:00:00Z';
const source = 'Built Python APIs.';
const document = { documentType: 'cv', skills: ['Python'], language: 'en', education: [], experience: [], projects: [],
  requirements: [], responsibilities: [], evidence: [], warnings: [], sourceSegments: [{ sourceId: 'p1', text: source }], schemaVersion: '2.0' };
const result = { score: 100, scoreVersion: 'condition-evidence-v3', categoryScores: { skills: 100 }, mandatoryGaps: [], warnings: [],
  reference: { id: 'ref_backend', careerId: 'backend', title: 'software developer', version: 1, sourceKind: 'catalog', sourceUri: 'https://example.invalid/career' },
  requirements: [{ id: 'r1', description: 'Python', evidence: [{ sourceId: 'p1', quote: source }], jdEvidence: [], outcome: 'met', category: 'skills', points: 1, mandatory: true, reason: 'Có bằng chứng Python trong CV.' }] };

for (const width of [1440, 390]) test(`saved history opens exact results without AI and resumes confirmed CV at ${width}px`, async ({ page }) => {
  test.setTimeout(60_000); // several full-page screenshots
  await page.setViewportSize({ width, height: 1000 });
  const writes: string[] = [];
  let superseded = false;
  let listFail = false;
  let jdMode = false;
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic', expiresIn: 3600,
    user: { id: 'owner', email: 'synthetic@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', async route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    expect(req.headers().authorization).toBe('Bearer synthetic');
    if (req.method() !== 'GET') writes.push(path);
    if (path === '/api/documents') {
      if (listFail) return route.fulfill({ status: 503, json: { detail: 'Document history unavailable' } });
      const next = url.searchParams.has('cursor');
      return route.fulfill({ json: { items: [{ cvId: next ? 'cv_second' : 'cv_saved', filename: next ? 'CV thứ hai.pdf' : 'CV đã lưu.pdf', createdAt: time,
        documentType: 'cv', state: 'COMPLETED', jobId: 'job_old', taskId: 'parse_old' }], nextCursor: next ? null : 'page2' } });
    }
    if (path.endsWith('/extractions')) return route.fulfill({ json: { items: [
      { jobId: 'job_new', taskId: 'parse_new', state: 'FAILED', createdAt: time, attempt: 1 },
      { jobId: 'job_old', taskId: 'parse_old', state: 'COMPLETED', createdAt: time, attempt: 0 }], nextCursor: null } });
    if (path.includes('/extractions/')) return route.fulfill({ json: { cvId: 'cv_saved', filename: 'CV đã lưu.pdf', documentType: 'cv', jobId: path.endsWith('job_new') ? 'job_new' : 'job_old',
      taskId: 'parse_old', state: path.endsWith('job_new') ? 'FAILED' : 'COMPLETED', result: { extractedData: document }, latestRevisionId: 'rev_saved' } });
    if (path === '/api/documents/revisions/rev_saved') return route.fulfill({ json: { revisionId: 'rev_saved', cvId: 'cv_saved', parentId: 'job_old',
      confirmed: true, superseded, data: document, createdAt: time } });
    if (path === '/api/documents/revisions/rev_jd') return route.fulfill({ json: { revisionId: 'rev_jd', cvId: 'jd_saved', parentId: 'job_jd',
      confirmed: true, superseded: false, createdAt: time, data: { ...document, documentType: 'jd', requirements: [{ description: 'Python', evidence: [{ sourceId: 'p1', quote: source }] }] } } });
    if (path === '/api/matches') return route.fulfill({ json: { items: [{ taskId: 'match_saved', filename: 'CV đã lưu.pdf', target: jdMode ? 'JD Backend.pdf' : 'software developer',
      mode: jdMode ? 'specific_jd' : 'career_reference', createdAt: time, state: 'COMPLETED', score: 100 }], nextCursor: null } });
    if (path === '/api/matches/match_saved/history') return route.fulfill({ json: { taskId: 'match_saved', filename: 'CV đã lưu.pdf', target: jdMode ? 'JD Backend.pdf' : 'software developer',
      cvRevisionId: 'rev_saved', jdRevisionId: jdMode ? 'rev_jd' : null, referenceId: jdMode ? null : 'ref_backend', match: { taskId: 'match_saved', state: 'COMPLETED', superseded,
        mode: jdMode ? 'specific_jd' : 'career_reference', cvRevisionId: 'rev_saved', jdRevisionId: jdMode ? 'rev_jd' : null, referenceId: jdMode ? null : 'ref_backend', errorCode: null, result: jdMode ? { ...result, reference: null } : result } } });
    if (path === '/api/careers') return route.fulfill({ json: [{ referenceId: 'ref_backend', careerId: 'backend', title: 'software developer', version: 1, language: 'en', sourceKind: 'catalog', sourceUri: 'https://example.invalid/career', collectedAt: time }] });
    return route.fulfill({ status: 404, json: { detail: 'Not found' } });
  });
  const folder = resolve('..', '.local/ui-review/history');
  async function capture(name: string) {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: `${folder}/${width}-${name}.png`, fullPage: true, animations: 'disabled' });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  async function navigate() {
    await expect(page.locator('.workspace-header')).toBeVisible();
    const menu = page.getByRole('button', { name: 'Mở menu', exact: true });
    if (await menu.isVisible()) await menu.click();
    await page.getByRole('button', { name: 'Lịch sử tư vấn AI', exact: true }).click();
    await page.getByRole('tab', { name: 'Lịch sử CV & đối chiếu', exact: true }).click();
  }
  await page.goto('/'); await navigate();
  await expect(page.getByRole('heading', { name: 'CV đã lưu.pdf', exact: true })).toBeVisible();
  await capture('documents');
  await page.getByRole('button', { name: 'Xem thêm lịch sử', exact: true }).click();
  await expect(page.locator('.history-row:visible')).toHaveCount(2);
  await page.locator('.history-row:visible').first().getByRole('button', { name: 'Xem chi tiết' }).click();
  await expect(page.getByRole('button', { name: 'Tiếp tục với CV này', exact: true })).toBeVisible();
  await capture('document-detail');
  await page.locator('.history-attempts:visible').getByRole('button').filter({ hasText: 'Có lỗi' }).click();
  await expect(page.getByText('Lượt này chưa có kết quả hoàn tất để xem.', { exact: false })).toBeVisible();
  await page.locator('.history-attempts:visible').getByRole('button').filter({ hasText: 'Hoàn tất' }).click();
  await expect(page.getByRole('button', { name: 'Tiếp tục với CV này', exact: true })).toBeVisible();
  expect(writes).toEqual([]);
  await page.getByRole('button', { name: 'Tiếp tục với CV này', exact: true }).click();
  await expect(page.getByRole('button', { name: 'CV đã xác nhận', exact: true })).toBeDisabled();
  expect(writes).toEqual([]);
  await navigate();
  await page.getByRole('button', { name: 'Kết quả đối chiếu', exact: true }).click();
  await expect(page.locator('.history-score:visible')).toHaveText('100/100');
  await capture('matches');
  await page.getByRole('button', { name: 'Xem chi tiết', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu', exact: true })).toBeVisible();
  await expect(page.getByText(source, { exact: true })).toBeVisible();
  await capture('match-detail');
  await page.getByRole('button', { name: 'Chế độ tối', exact: true }).click();
  await capture('match-detail-dark');
  await page.getByRole('button', { name: 'Trở lại danh sách', exact: true }).click();
  superseded = true;
  await page.getByRole('button', { name: 'Xem chi tiết', exact: true }).click();
  await expect(page.getByText('Đầu vào đã có bản chỉnh sửa mới.', { exact: false })).toBeVisible();
  await capture('superseded');
  await expect(page.getByRole('button', { name: 'Đối chiếu mới từ tài liệu này', exact: true })).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu', exact: true })).toBeVisible();
  expect(writes).toEqual([]);
  await page.getByRole('button', { name: 'Trở lại danh sách', exact: true }).click();
  superseded = false; jdMode = true;
  await page.getByRole('button', { name: 'Tải lại', exact: true }).click();
  await expect(page.getByText('JD Backend.pdf', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Xem chi tiết', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu', exact: true }).getByRole('heading', { name: 'JD Backend.pdf', exact: true })).toBeVisible();
  await capture('jd-match');
  await page.getByRole('button', { name: 'Đối chiếu mới từ tài liệu này', exact: true }).click();
  await expect(page.getByRole('button', { name: 'JD đã xác nhận', exact: true })).toBeDisabled();
  expect(writes).toEqual([]);
  await page.reload(); await navigate();
  await expect(page.getByRole('heading', { name: 'CV đã lưu.pdf', exact: true })).toBeVisible();
  listFail = true;
  await page.getByRole('button', { name: 'Tải lại', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Dịch vụ lịch sử chưa sẵn sàng');
  await capture('error');
  listFail = false;
  await page.getByRole('button', { name: 'Thử lại', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'CV đã lưu.pdf', exact: true })).toBeVisible();
});
