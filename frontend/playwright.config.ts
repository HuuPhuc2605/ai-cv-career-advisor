import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://127.0.0.1:5174', channel: 'msedge', headless: true },
  webServer: { command: 'npm run preview -- --port 5174', url: 'http://127.0.0.1:5174', reuseExistingServer: false },
});
