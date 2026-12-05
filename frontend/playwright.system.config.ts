import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e/system',
  timeout: 30_000,
  expect: { timeout: 10_000 },
  workers: 1,
  reporter: process.env.CI ? [['line'], ['junit', { outputFile: 'test-results/system-e2e.xml' }]] : 'list',
  use: {
    baseURL: process.env.E2E_API_BASE_URL || 'http://127.0.0.1:8080',
    extraHTTPHeaders: {
      Accept: 'application/json',
      Origin: process.env.E2E_ORIGIN || 'http://127.0.0.1:8080',
    },
  },
});
