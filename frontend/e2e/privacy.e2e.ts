import { Page } from '@playwright/test';

import { expect, signedIn, test, waitForServiceWorker } from './fixtures';

/**
 * Datenschutzhinweise und Einwilligung (#45). Die echte erste Bestätigung durchläuft `auth.setup.ts` mit
 * `sportler1`; hier spielt der Test eine neue Fassung vor, damit er bei jedem Lauf gleich abläuft. Das Verhalten
 * des Servers (403 `consent-required`, gespeicherte Version) prüft ConsentIT.
 */
async function newVersionPending(page: Page): Promise<{ accepted: () => number | null }> {
  let accepted: number | null = null;
  await page.route('/api/account/consent', async (route) => {
    if (route.request().method() === 'POST') {
      accepted = (route.request().postDataJSON() as { noticeVersion: number }).noticeVersion;
      await route.fulfill({
        json: {
          currentVersion: 99,
          acceptedVersion: 99,
          acceptedAt: new Date().toISOString(),
          required: false,
        },
      });
      return;
    }
    await route.fulfill({
      json:
        accepted === null
          ? {
              currentVersion: 99,
              acceptedVersion: 1,
              acceptedAt: '2026-11-20T08:00:00Z',
              required: true,
            }
          : {
              currentVersion: 99,
              acceptedVersion: 99,
              acceptedAt: new Date().toISOString(),
              required: false,
            },
    });
  });
  await page.route('/api/public/privacy-notice', async (route) => {
    const response = await route.fetch();
    const notice = (await response.json()) as Record<string, unknown>;
    await route.fulfill({ response, json: { ...notice, noticeVersion: 99 } });
  });
  return { accepted: () => accepted };
}

test.describe('Datenschutzhinweise', () => {
  test.use(signedIn);

  test.describe('mit vorgespielter neuer Fassung', () => {
    // Sobald der Service Worker die Seite steuert, sieht page.route() in WebKit ihre Anfragen nicht mehr
    test.use({ serviceWorkers: 'block' });

    test('fragt nach einer neuen Fassung vor der Nutzung und kehrt danach zum Ziel zurück', async ({
      page,
    }) => {
      const consent = await newVersionPending(page);
      await page.goto('/plans');
      await expect(page).toHaveURL(/\/consent\?returnUrl=%2Fplans$/);
      await expect(
        page.getByRole('heading', { level: 1, name: 'Neue Datenschutzhinweise' }),
      ).toBeVisible();

      const confirm = page.getByRole('button', { name: 'Bestätigen & fortfahren' });
      await expect(confirm).toBeDisabled();
      await page.getByRole('button', { name: 'Datenschutzhinweise lesen' }).click();
      const sheet = page.getByRole('dialog', { name: 'Datenschutzhinweise' });
      await expect(sheet.getByText(/Server in Deutschland/).first()).toBeVisible();
      await sheet.getByRole('button', { name: 'Zurück zur Bestätigung' }).click();

      await page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ }).check();
      await expect(confirm).toBeEnabled();
      await confirm.click();
      await expect(page).toHaveURL(/\/plans$/);
      expect(consent.accepted()).toBe(99);
    });
  });

  test('sind in den Einstellungen jederzeit lesbar, auch im Flugmodus', async ({
    page,
    context,
    browserName,
  }) => {
    test.skip(
      browserName !== 'chromium',
      'Offline-Emulation erfasst Service Worker nur in Chromium zuverlässig',
    );
    await page.goto('/settings');
    await expect(page.getByText(/Zugestimmt am .* \(Version \d+\)\./)).toBeVisible();
    await page.getByRole('link', { name: 'Datenschutzhinweise lesen' }).click();
    await expect(page).toHaveURL(/\/settings\/privacy$/);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Datenschutzhinweise' }),
    ).toBeVisible();
    await expect(page.getByRole('heading', { level: 3, name: 'Kontrahenten-Modus' })).toBeVisible();
    await waitForServiceWorker(page);

    await context.setOffline(true);
    await page.reload();
    await expect(page.getByText(/Ohne Verbindung: Du siehst die auf diesem Gerät/)).toBeVisible();
    await expect(page.getByRole('heading', { level: 3, name: 'Kontrahenten-Modus' })).toBeVisible();
    await context.setOffline(false);
  });

  test('sind ohne Anmeldung abrufbar', async ({ playwright, baseURL }) => {
    const anonymous = await playwright.request.newContext({
      baseURL,
      storageState: { cookies: [], origins: [] },
    });
    const response = await anonymous.get('/api/public/privacy-notice');
    expect(response.ok()).toBe(true);
    expect((await anonymous.get('/api/account/consent')).status()).toBe(401);
    const notice = (await response.json()) as { noticeVersion: number; textDe: string };
    expect(notice.noticeVersion).toBeGreaterThan(0);
    expect(notice.textDe).toContain('Datenschutzhinweise');
    await anonymous.dispose();
  });
});
