import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const root = resolve(import.meta.dirname, '../../../');

test('contract inventory names the runtime gateway boundaries', async () => {
  const inventory = await readFile(resolve(root, 'architecture/api-contract/public/route-inventory.md'), 'utf8');
  const openapi = await readFile(resolve(root, 'architecture/api-contract/public/gateway.openapi.yaml'), 'utf8');
  const asyncapi = await readFile(resolve(root, 'architecture/api-contract/events/asyncapi.yaml'), 'utf8');

  for (const marker of ['Documents', 'Workflow', 'Matching', 'Chat', 'GitHub', 'CV Builder', 'Admin routes']) {
    assert.match(inventory, new RegExp(marker.replace(' ', '\\s+')));
  }
  for (const path of ['/api/documents', '/api/workflows', '/api/matches/{taskId}', '/api/cv-builder/jobs/{jobId}/pdf']) {
    assert.match(openapi, new RegExp(path.replace(/[{}]/g, '\\$&')));
  }
  assert.match(asyncapi, /address: match\.requested/);
  assert.match(asyncapi, /address: matching\.completed/);
  assert.doesNotMatch(asyncapi, /address: matching\.requested/);
});
