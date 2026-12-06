import { expect, test as setup } from '@playwright/test';

import { AUTH_FILE } from './paths';

/**
 * Meldet `sportler1` einmal über Keycloak an und speichert den Zustand für alle Tests (storageState). Bei der ersten
 * Anmeldung (frische Datenbank, z. B. in der CI) und nach einer neuen Fassung bestätigt die Person die
 * Datenschutzhinweise über die echte Abfrage (#45).
 */
setup('Anmeldung sportler1', async ({ page, baseURL }) => {
  const appOrigin = new URL(baseURL ?? 'http://localhost:8080').origin;
  await page.goto('/oauth2/authorization/keycloak');
  await page.locator('#username').fill('sportler1');
  await page.locator('#password').fill('sportler1');
  await page.locator('#kc-login').click();
  // Zurück in der App, nicht mehr auf der Anmeldeseite von Keycloak
  await page.waitForURL(
    (url) => url.origin === appOrigin && !/^\/(login|oauth2)\//.test(url.pathname),
  );
  // Die App merkt sich die Anmeldung auf dem Gerät (`SESSION_HINT_KEY`) und lädt beim nächsten Start vorab (#258)
  await page.waitForFunction(() => localStorage.getItem('gymprint.signedIn') === '1');
  const account = await page.request.get('/api/account');
  expect(account.ok()).toBe(true);
  const consent = (await (await page.request.get('/api/account/consent')).json()) as {
    required: boolean;
  };
  if (consent.required) {
    await page.goto('/consent');
    await page
      .getByRole('checkbox', { name: /Datenschutzhinweise gelesen|privacy notice/ })
      .check();
    await page.getByRole('button', { name: /Bestätigen & fortfahren|Confirm & continue/ }).click();
    // Die erste Bestätigung führt ins Erstgespräch (#112)
    await page.waitForURL((url) => url.pathname === '/onboarding');
  }
  const after = (await (await page.request.get('/api/account/consent')).json()) as {
    required: boolean;
  };
  expect(after.required).toBe(false);
  // Ohne Gerätekennung (`DEVICE_ID_KEY`), sonst wären alle Kontexte mit dieser Anmeldung dasselbe Gerät (#72, #76)
  await page.evaluate(() => localStorage.removeItem('gp.deviceId'));
  // Ohne Merker der lokalen Kopie (#280): Die IndexedDB gehört nicht zum gespeicherten Zustand, jeder Kontext beginnt leer
  await page.context().clearCookies({ name: 'gymprint-local' });
  await page.context().storageState({ path: AUTH_FILE });
});
