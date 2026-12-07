import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';

for (const width of [1440, 390]) test(`workspace design and primary task at ${width}px`, async ({ page }) => {
  await page.setViewportSize({ width, height: 1000 });
  const folder = resolve('..', '.local/ui-review', process.env.UI_REVIEW_LABEL || 'workspace-redesign');
  const text = 'Built Python and FastAPI APIs. Used PostgreSQL and Docker.';
  const data = (role: string) => ({ documentType: role, language: 'en', schemaVersion: '2.0',
    skills: ['Python', 'FastAPI', 'PostgreSQL', 'Docker', 'Git'], warnings: [], evidence: [], responsibilities: [],
    education: [{ school: 'Đại học Ví dụ', degree: 'Công nghệ thông tin' }],
    experience: [{ company: 'Example Studio', role: 'Backend Intern', description: text }],
    projects: [{ name: 'Task Board', description: text }], sourceSegments: [{ sourceId: `${role}-source`, text }],
    requirements: role === 'jd' ? ['Python', 'FastAPI', 'PostgreSQL', 'Docker', 'Git'].map(description => ({ description,
      evidence: [{ sourceId: 'jd-source', quote: text }] })) : [] });
  let matchInput: Record<string, unknown> = {};
  let releaseExtraction: (() => void) | undefined;
  let extracting = false;
  await page.route('**/auth/**', route => route.fulfill({ json: { accessToken: 'synthetic-token', expiresIn: 3600,
    user: { id: 'synthetic-user', email: 'sample@example.invalid', fullName: 'Minh Anh' } } }));
  await page.route('**/api/**', async route => {
    if(new URL(route.request().url()).pathname === '/api/admin/access') return route.fulfill({json:{role:'user',blocked:false}});
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/careers') return route.fulfill({ json: [{ referenceId: 'ref-backend', careerId: 'backend', title: 'Backend Developer',
      version: 1, language: 'en', sourceKind: 'catalog', sourceUri: 'https://example.invalid/career', collectedAt: '2026-10-14T00:00:00Z' }] });
    if (path === '/api/documents') return route.fulfill({ status: 201, json: { cvId: 'doc_' + (new URL(route.request().url()).searchParams.get('documentType') || 'cv') } });
    if (path === '/api/workflows') return route.fulfill({ status: 201, json: { data: { taskId: 'parse_' + route.request().postDataJSON().cvId } } });
    if (/^\/api\/documents\/doc_(cv|jd)$/.test(path)) {
      const role = path.endsWith('jd') ? 'jd' : 'cv';
      if (role === 'cv' && !extracting) {
        extracting = true;
        await new Promise<void>(done => { releaseExtraction = done; });
      }
      return route.fulfill({ json: { state: 'COMPLETED', taskId: `parse_doc_${role}`, jobId: `job_${role}`, result: { extractedData: data(role) } } });
    }
    if (path.endsWith('/revisions')) return route.fulfill({ status: 201, json: { revisionId: `rev_${route.request().postDataJSON().data.documentType}` } });
    if (path.endsWith('/confirm')) return route.fulfill({ json: { revisionId: path.split('/').at(-2), confirmed: true } });
    if (path === '/api/workflows/matches') { matchInput = route.request().postDataJSON(); return route.fulfill({ status: 201, json: { data: { taskId: 'match_design' } } }); }
    if (path === '/api/matches/match_design') return route.fulfill({ json: { taskId: 'match_design', state: 'COMPLETED', superseded: false,
      mode: 'specific_jd', cvRevisionId: matchInput.cvRevisionId, jdRevisionId: matchInput.jdRevisionId, referenceId: null, errorCode: null,
      result: { score: 60, scoreVersion: 'condition-evidence-v3', categoryScores: { skills: 60 }, mandatoryGaps: ['r4', 'r5'], warnings: [],
        requirements: ['Python', 'FastAPI', 'PostgreSQL', 'Docker', 'Git'].map((description, i) => ({ id: `r${i + 1}`, description,
          mandatory: true, category: 'skills', outcome: i < 3 ? 'met' : 'not_evidenced', points: i < 3 ? 1 : 0,
          reason: i < 3 ? 'CV có bằng chứng sử dụng kỹ năng trong dự án.' : 'Cần bổ sung bằng chứng thực tế trong CV.',
          evidence: i < 3 ? [{ sourceId: 'cv-source', quote: text }] : [], jdEvidence: [{ sourceId: 'jd-source', quote: text }] })) } } });
    return route.fulfill({ json: { data: { currentState: 'PARSING' } } });
  });
  async function capture(name: string) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: `${folder}/${width}-${name}.png`, fullPage: true, animations: 'disabled' });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'CV của bạn', exact: true })).toBeVisible();
  await capture('home');
  expect(await page.evaluate(() => Array.from(document.fonts).some(font => font.family === 'Noto Serif' && font.status === 'loaded'))).toBe(true);
  const menu = page.getByRole('button', { name: 'Mở menu', exact: true });
  if (await menu.isVisible()) {
    await expect(page.locator('.sidebar')).toHaveAttribute('inert', '');
    await menu.click();
    await expect(page.getByRole('dialog', { name: 'Menu không gian CV' })).toBeVisible();
    await page.keyboard.press('Shift+Tab');
    await expect(page.getByRole('button', { name: 'Về trang chủ', exact: true })).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(page.getByRole('button', { name: 'Về trang chủ', exact: true })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(menu).toBeFocused();
    await menu.click();
  }
  await page.getByRole('button', { name: 'CV, Đối chiếu & Bằng chứng', exact: true }).click();
  await capture('initial');
  await page.getByRole('region', { name: 'CV của bạn', exact: true }).getByLabel('Chọn CV để đối chiếu', { exact: true }).setInputFiles({ name: 'CV_Minh_Anh.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await capture('selected');
  await page.getByRole('region', { name: 'CV của bạn', exact: true }).getByRole('button', { name: 'Trích xuất CV', exact: true }).click();
  await expect.poll(() => extracting).toBe(true);
  await capture('processing');
  releaseExtraction?.();
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toBeVisible();
  await capture('review');
  await page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true }).click();
  await expect(page.getByRole('button', { name: 'CV đã xác nhận', exact: true })).toBeDisabled();
  await page.getByRole('region', { name: 'JD tuyển dụng', exact: true }).getByLabel('Chọn JD để đối chiếu', { exact: true }).setInputFiles({ name: 'JD_Backend.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-synthetic') });
  await page.getByRole('button', { name: 'Trích xuất JD', exact: true }).click();
  await page.getByRole('button', { name: 'Xác nhận nội dung JD', exact: true }).click();
  await expect(page.getByRole('button', { name: 'JD đã xác nhận', exact: true })).toBeDisabled();
  await capture('ready');
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu', exact: true })).toBeVisible();
  await capture('result');
  await page.getByRole('button', { name: 'Chế độ tối', exact: true }).click();
  await capture('result-dark');
  await page.getByLabel('Lọc kết quả').selectOption('not_evidenced');
  await expect(page.locator('.match-requirement')).toHaveCount(2);
  if (await page.getByRole('button', { name: 'Xem và chỉnh sửa tài liệu', exact: true }).isVisible()) await page.getByRole('button', { name: 'Xem và chỉnh sửa tài liệu', exact: true }).click();
  await page.getByRole('button', { name: 'Bỏ JD', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Kết quả đối chiếu', exact: true })).toHaveCount(0);
  await page.getByRole('region', { name: 'JD tuyển dụng', exact: true }).getByLabel('Chọn JD để đối chiếu', { exact: true }).setInputFiles({ name: 'invalid.txt', mimeType: 'text/plain', buffer: Buffer.from('synthetic') });
  await expect(page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true })).toBeDisabled();
  await expect(page.locator('.match-selected-target')).not.toContainText('trong JD đã xác nhận');
  await capture('error-dark');
});
