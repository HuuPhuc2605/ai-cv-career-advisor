import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import { inferMode, validateDocument } from './document-rules.ts';
test('JD hiện diện quyết định chế độ, không dùng kết quả validation để fallback', () => {
  assert.equal(inferMode(false), 'career_reference');
  assert.equal(inferMode(true), 'specific_jd');
  assert.ok(validateDocument({ name: 'jd.txt', size: 42 }));
  assert.equal(inferMode(true), 'specific_jd');
});
test('PDF/DOCX, tệp trống và ranh giới dung lượng', () => {
  assert.equal(
    validateDocument({ name: 'cv.PDF', size: 10 * 1024 * 1024 }),
    null,
  );
  assert.equal(validateDocument({ name: 'cv.docx', size: 42 }), null);
  assert.ok(validateDocument({ name: 'cv.pdf', size: 0 }));
  assert.ok(validateDocument({ name: 'cv.pdf', size: 10 * 1024 * 1024 + 1 }));
  assert.ok(validateDocument({ name: 'cv.pdf.exe', size: 42 }));
});
