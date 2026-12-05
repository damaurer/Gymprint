import {
  expect,
  expectAccessible,
  focusOrder,
  signedIn,
  test,
  waitForServiceWorker,
} from './fixtures';

test.describe('Willkommen', () => {
  test('lädt und bietet die Anmeldung an', async ({ page }) => {
    await page.goto('/welcome');
    await expect(page).toHaveTitle('Willkommen · Gymprint');
    await expect(page.getByRole('heading', { level: 1, name: 'Gymprint' })).toBeVisible();
    const login = page.getByRole('button', { name: 'Anmelden' });
    await expect(login).toBeVisible();
    expect((await focusOrder(page, 1))[0]).toBe('Anmelden');

    await login.click();
    await expect(page).toHaveURL(/\/realms\/gymprint\/protocol\/openid-connect\/auth/);
  });

  test('startet nach dem ersten Besuch auch offline', async ({ page, context, browserName }) => {
    test.skip(
      browserName !== 'chromium',
      'Offline-Emulation erfasst Service Worker nur in Chromium zuverlässig',
    );
    await page.goto('/welcome');
    await waitForServiceWorker(page);

    await context.setOffline(true);
    await page.reload();
    await expect(page.getByRole('button', { name: 'Anmelden' })).toBeVisible();
    await page.goto('/plans');
    await expect(page.getByRole('heading', { level: 1, name: 'Pläne' })).toBeVisible();
    await context.setOffline(false);
  });
});

test.describe('Angemeldet', () => {
  test.use(signedIn);

  test('zeigt den Rahmen mit Konto und Navigation', async ({ page }) => {
    await page.goto('/settings');
    await expect(page.getByRole('heading', { level: 1, name: 'Einstellungen' })).toBeVisible();
    await expect(page.getByRole('navigation').first()).toBeVisible();
    await expectAccessible(page);
  });
});
