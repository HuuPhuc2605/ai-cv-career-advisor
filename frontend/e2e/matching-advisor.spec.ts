import { test, expect } from '@playwright/test';

const cv = {
  documentType: 'cv',
  language: 'vi',
  schemaVersion: '2.0',
  skills: ['React'],
  education: [],
  experience: [],
  projects: [],
  requirements: [],
  responsibilities: [],
  evidence: [],
  warnings: [],
  sourceSegments: [{ sourceId: 'cv-source', text: 'Đã xây dựng giao diện bằng React.' }],
};
const career = {
  referenceId: 'ref_frontend',
  careerId: 'frontend',
  title: 'Frontend Developer',
  version: 1,
  language: 'vi',
  sourceKind: 'catalog',
  sourceUri: 'https://example.invalid/frontend',
  collectedAt: '2026-12-17T00:00:00Z',
};
const result = {
  score: 50,
  scoreVersion: 'condition-evidence-v3',
  categoryScores: { skills: 50 },
  mandatoryGaps: ['skill-ajax'],
  warnings: [],
  requirements: [{
    id: 'skill-ajax',
    description: 'AJAX hoặc Fetch API',
    category: 'skills',
    mandatory: true,
    outcome: 'not_evidenced',
    points: 0,
    reason: 'CV chưa có dẫn chứng về kỹ năng này.',
    evidence: [],
    jdEvidence: [{ sourceId: 'career-source', quote: 'AJAX hoặc Fetch API' }],
  }, {
    id: 'skill-react',
    description: 'React',
    category: 'skills',
    mandatory: true,
    outcome: 'met',
    points: 1,
    reason: 'CV có dẫn chứng trực tiếp.',
    evidence: [{ sourceId: 'cv-source', quote: 'Đã xây dựng giao diện bằng React.' }],
    jdEvidence: [{ sourceId: 'career-source', quote: 'React' }],
  }],
};

test('an unmet matching requirement opens a matching-bound Advisor draft without sending it', async ({ page }) => {
  let cvRevisionId = '';
  let createdChat: Record<string, unknown> | null = null;
  let sentMessages = 0;
  await page.route('**/auth/**', route => route.fulfill({
    json: { accessToken: 'synthetic-token', expiresIn: 3600, user: { id: 'synthetic-user', email: 'sample@example.invalid', fullName: 'Ứng viên thử' } },
  }));
  await page.route('**/api/**', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role: 'user', blocked: false } });
    if (path === '/api/careers') return route.fulfill({ json: [career] });
    if (path === '/api/documents' && request.method() === 'POST') return route.fulfill({ status: 201, json: { cvId: 'cv-new' } });
    if (path === '/api/workflows' && request.method() === 'POST') return route.fulfill({ status: 201, json: { data: { taskId: 'parse-cv' } } });
    if (path === '/api/workflows/parse-cv') return route.fulfill({ json: { data: { currentState: 'PARSING' } } });
    if (path === '/api/documents/cv-new') return route.fulfill({ json: {
      taskId: 'parse-cv', jobId: 'job-cv', state: 'COMPLETED', result: { extractedData: cv },
    } });
    if (path === '/api/documents/cv-new/revisions' && request.method() === 'POST') {
      return route.fulfill({ status: 201, json: { revisionId: 'revision-cv' } });
    }
    if (path === '/api/documents/revisions/revision-cv/confirm') {
      return route.fulfill({ json: { revisionId: 'revision-cv', confirmed: true } });
    }
    if (path === '/api/workflows/comparisons' && request.method() === 'POST') {
      cvRevisionId = String(request.postDataJSON().cvRevisionId);
      return route.fulfill({ status: 201, json: { data: { comparisonId: 'comparison-1' } } });
    }
    if (path === '/api/comparisons/comparison-1') return route.fulfill({ json: {
      comparisonId: 'comparison-1',
      cvRevisionId,
      mode: 'career_reference',
      state: 'COMPLETED',
      partial: false,
      candidateTotal: 1,
      selectedTotal: 1,
      completedCount: 1,
      failedCount: 0,
      items: [{
        itemId: 'item-1',
        taskId: 'match-task-1',
        selectionOrder: 0,
        targetType: 'career',
        jdRevisionId: null,
        referenceId: career.referenceId,
        target: career.title,
        state: 'COMPLETED',
        score: result.score,
        result,
        errorCode: null,
      }],
    } });
    if (path === '/api/chat/sessions' && request.method() === 'POST') {
      createdChat = { ...request.postDataJSON(), created_at: '2026-12-17T00:00:00Z' };
      return route.fulfill({ status: 201, json: createdChat });
    }
    if (path === '/api/chat/sessions' && request.method() === 'GET') {
      return route.fulfill({ json: { items: createdChat ? [createdChat] : [] } });
    }
    if (path.startsWith('/api/chat/sessions/') && path.endsWith('/messages')) {
      sentMessages++;
      return route.fulfill({ status: 201, json: {} });
    }
    if (path.startsWith('/api/chat/sessions/')) {
      return route.fulfill({ json: { session: createdChat, turns: [] } });
    }
    return route.fulfill({ status: 404, json: { detail: 'Not found' } });
  });

  await page.goto('/');
  await expect(page.locator('.workspace-header')).toBeVisible();
  const menu = page.getByRole('button', { name: 'Mở menu', exact: true });
  if (await menu.isVisible()) await menu.click();
  await page.locator('nav[aria-label]').getByRole('button').first().click();
  await page.getByLabel('Chọn CV để đối chiếu', { exact: true }).first().setInputFiles({
    name: 'CV.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-synthetic'),
  });
  await page.getByRole('region', { name: 'CV của bạn', exact: true }).getByRole('button', { name: 'Trích xuất CV', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Xác nhận nội dung CV', exact: true }).click();
  await expect(page.getByRole('button', { name: 'CV đã xác nhận', exact: true })).toBeDisabled();
  await page.getByLabel('Nghề mục tiêu', { exact: true }).selectOption(career.referenceId);
  await page.getByRole('button', { name: 'Chạy đối chiếu CV', exact: true }).click();

  const requirement = page.locator('.match-requirement').filter({ hasText: 'AJAX hoặc Fetch API' });
  const askButton = requirement.getByRole('button', { name: 'Hỏi Tư vấn AI cách bổ sung' });
  await expect(askButton).toBeVisible();
  await expect(page.locator('.match-requirement').filter({ hasText: 'React' })
    .getByRole('button', { name: 'Hỏi Tư vấn AI cách bổ sung' })).toHaveCount(0);
  await askButton.click();

  await expect.poll(() => createdChat).not.toBeNull();
  expect(createdChat).toMatchObject({
    title: 'Bổ sung: AJAX hoặc Fetch API',
    context: { kind: 'matching', taskId: 'match-task-1' },
  });
  await expect(page.getByRole('tab', { name: 'Tư vấn AI' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByRole('textbox', { name: 'Câu hỏi của bạn' })).toHaveValue(/AJAX hoặc Fetch API.*kinh nghiệm thật.*không tự tạo/);
  expect(sentMessages).toBe(0);
});
