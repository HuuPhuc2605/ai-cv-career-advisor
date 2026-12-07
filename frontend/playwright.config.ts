import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  // Gateway contract tests need a live stack; run them with playwright.system.config.ts.
  testIgnore: 'system/**',
  use: { baseURL: 'http://127.0.0.1:5174', channel: 'msedge', headless: true },
  webServer: { command: 'npm run preview -- --port 5174', url: 'http://127.0.0.1:5174', reuseExistingServer: false },
});
