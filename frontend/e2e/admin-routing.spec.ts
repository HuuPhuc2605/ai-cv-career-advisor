import { test, expect } from '@playwright/test';
import type { Page } from '@playwright/test';

async function identity(page: Page, role: 'admin' | 'user', restored = true) {
  let signedIn = restored;
  await page.route('**/auth/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/auth/login') signedIn = true;
    if (path === '/auth/logout') { signedIn = false; return route.fulfill({ json: { message: 'Signed out' } }); }
    return route.fulfill({ status: signedIn ? 200 : 401, json: signedIn ? { accessToken: 'synthetic', expiresIn: 3600,
      user: { id: 'routing-' + role, email: role + '@example.invalid', fullName: 'Tài khoản kiểm thử' } } : { error: 'No session' } });
  });
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/admin/access') return route.fulfill({ json: { role, blocked: false } });
    if (path === '/api/admin/overview') return route.fulfill({ json: { services: ['user','parser','workflow','matcher','advisor'].map(service=>({service,available:true})) } });
    if (path.endsWith('/stats')) return route.fulfill({ json: { accounts: 12, references: 83 } });
    return route.fulfill({ json: { items: [], total: 0, page: 1, limit: 20, nextCursor: null } });
  });
}

test('restored Admin opens an independent console automatically and keeps deep links', async ({ page }) => {
  await identity(page, 'admin');
  await page.goto('/');
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole('navigation', { name: 'Điều hướng quản trị' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Điều hướng workspace' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Mở chat tư vấn AI' })).toHaveCount(0);
  await page.getByRole('link', { name: 'Tài khoản', exact: true }).click();
  await expect(page).toHaveURL(/\/admin\/users$/);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Quản lý tài khoản', level: 1 })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/admin$/);
});

test('normal login routes Admin directly into the console', async ({ page }) => {
  await identity(page, 'admin', false);
  await page.goto('/');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill('admin@example.invalid');
  await page.locator('input[name="password"]').fill('Synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole('heading', { name: 'Tổng quan hệ thống', level: 1 })).toBeVisible();
  await expect(page.getByRole('button', { name: 'CV, Đối chiếu & Bằng chứng', exact: true })).toHaveCount(0);
});

test('mobile Admin menu restores focus on Escape and closes after navigation', async ({page}) => {
  await page.setViewportSize({width:390,height:850});
  await identity(page,'admin');await page.goto('/admin');
  const trigger=page.getByRole('button',{name:'Mở menu quản trị'});
  await trigger.click();
  const drawer=page.getByRole('dialog',{name:'Menu quản trị'});
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole('button',{name:'Đóng menu quản trị'})).toBeFocused();
  await page.keyboard.press('Escape');await expect(trigger).toBeFocused();
  await trigger.click();await drawer.getByRole('link',{name:'Tài khoản',exact:true}).click();
  await expect(page).toHaveURL(/\/admin\/users$/);await expect(drawer).toHaveCount(0);
});

test('user is denied on Admin routes and can return to their workspace', async ({ page }) => {
  await identity(page, 'user');
  await page.goto('/admin/users');
  await expect(page.getByRole('heading', { name: 'Không có quyền quản trị' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Điều hướng quản trị' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Về không gian CV' }).click();
  await expect(page.getByRole('button', { name: 'CV, Đối chiếu & Bằng chứng', exact: true })).toBeVisible();
});

test('role lookup outage never renders a user workspace and offers retry', async ({ page }) => {
  await identity(page, 'admin');
  await page.route('**/api/admin/access', route => route.fulfill({ status: 503, json: { error: 'Không kiểm tra được quyền' } }));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Chưa kiểm tra được quyền truy cập' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Điều hướng workspace' })).toHaveCount(0);
  await page.unroute('**/api/admin/access');
  await page.getByRole('button', { name: 'Kiểm tra lại quyền' }).click();
  await expect(page).toHaveURL(/\/admin$/);
});

test('Admin login entry has its own copy and logout returns there', async ({ page }) => {
  await identity(page, 'admin', false);
  await page.goto('/admin/login');
  await expect(page.getByRole('heading', { name: 'Đăng nhập quản trị.' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Mở workspace demo' })).toHaveCount(0);
  await page.getByLabel('Email', { exact: true }).fill('admin@example.invalid');
  await page.locator('input[name="password"]').fill('Synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page).toHaveURL(/\/admin\/login$/);
  await expect(page.getByRole('heading', { name: 'Đăng nhập quản trị.' })).toBeVisible();
});
test('protected deep link survives login, reload and browser history', async ({ page }) => {
  await identity(page, 'user', false);
  await page.goto('/profile');
  await expect(page).toHaveURL(/\/login$/);
  await page.locator('input[name=email]').fill('user@example.invalid');
  await page.locator('input[name=password]').fill('Synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page).toHaveURL(/\/profile$/);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Tài khoản', level: 1, exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Lịch sử CV', exact: true }).click();
  await expect(page).toHaveURL(/\/cv$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/profile$/);
  await page.goForward();
  await expect(page).toHaveURL(/\/cv$/);
});

test('public routes, demo and unknown path', async ({ page }) => {
  await identity(page, 'user', false);
  await page.goto('/login');
  await page.getByRole('button', { name: 'Đăng ký', exact: true }).click();
  await expect(page).toHaveURL(/\/register$/);
  await page.goBack();
  await page.getByRole('button', { name: 'Quên mật khẩu?' }).click();
  await expect(page).toHaveURL(/\/forgot-password$/);
  await page.goto('/demo');
  await page.getByRole('button', { name: 'Phiên bản CV' }).click();
  await expect(page).toHaveURL(/\/demo\/versions$/);
  await page.reload();
  await expect(page.getByText('Demo tương tác')).toBeVisible();
  await page.goto('/unknown');
  await expect(page.getByRole('heading', { name: /404/ })).toBeVisible();
});
