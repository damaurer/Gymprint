import { expect, test as setup } from '@playwright/test';

import { AUTH_FILE } from './paths';

/** Meldet `sportler1` einmal über Keycloak an und speichert den Zustand für alle Tests (storageState). */
setup('Anmeldung sportler1', async ({ page }) => {
  await page.goto('/oauth2/authorization/keycloak');
  await page.locator('#username').fill('sportler1');
  await page.locator('#password').fill('sportler1');
  await page.locator('#kc-login').click();
  await page.waitForURL(
    (url) => url.port === new URL(page.url()).port && !url.pathname.startsWith('/realms'),
  );
  const account = await page.request.get('/api/account');
  expect(account.ok()).toBe(true);
  await page.context().storageState({ path: AUTH_FILE });
});
