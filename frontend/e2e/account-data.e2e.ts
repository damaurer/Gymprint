import { readFile } from 'node:fs/promises';

import { type APIRequestContext, type Download, type Page, request } from '@playwright/test';

import {
  expect,
  localDatabases,
  signedIn,
  syncedSeq,
  test,
  waitForServiceWorker,
} from './fixtures';

/** Keycloak aus compose.yaml; die Verwaltung (admin/admin) gibt es nur lokal und in der CI. */
const KEYCLOAK_URL = process.env['E2E_KEYCLOAK_URL'] ?? 'http://localhost:9080';

async function exportFile(page: Page): Promise<Record<string, unknown>> {
  const downloading = page.waitForEvent('download');
  await page.getByTestId('settings-export').click();
  const download: Download = await downloading;
  expect(download.suggestedFilename()).toMatch(/^gymprint-export-\d{4}-\d{2}-\d{2}\.json$/);
  return JSON.parse(await readFile(await download.path(), 'utf8')) as Record<string, unknown>;
}

async function openSettings(page: Page): Promise<void> {
  await page.goto('/settings');
  await expect(page.getByRole('heading', { level: 2, name: 'Gefahrenbereich' })).toBeVisible();
  await expect.poll(() => syncedSeq(page)).not.toBeNull();
}

/** Zugriff auf die Admin-API des Realms gymprint mit dem lokalen Verwaltungskonto. */
async function keycloakAdmin(): Promise<{ api: APIRequestContext; users: string }> {
  const login = await request.newContext({ baseURL: KEYCLOAK_URL });
  const token = await login.post('/realms/master/protocol/openid-connect/token', {
    form: { grant_type: 'password', client_id: 'admin-cli', username: 'admin', password: 'admin' },
  });
  expect(token.ok()).toBe(true);
  const { access_token } = (await token.json()) as { access_token: string };
  await login.dispose();
  const api = await request.newContext({
    baseURL: KEYCLOAK_URL,
    extraHTTPHeaders: { Authorization: `Bearer ${access_token}` },
  });
  return { api, users: '/admin/realms/gymprint/users' };
}

test.describe('Daten exportieren', () => {
  test.use(signedIn);

  test('online und offline erzeugte Exporte enthalten dieselben Daten', async ({
    page,
    context,
  }, testInfo) => {
    // Die Einstellungen von sportler1 ändert settings.e2e.ts in desktop-chromium; nur dort läuft
    // auch dieser Vergleich, damit kein anderes Projekt zwischen den beiden Exporten etwas ändert.
    test.skip(testInfo.project.name !== 'desktop-chromium', 'nur ein Projekt je Konto');
    await openSettings(page);
    await waitForServiceWorker(page);

    const online = await exportFile(page);
    expect(online).toMatchObject({ format: 'gymprint-export', schemaVersion: 1 });
    const sections = online['sections'] as Record<string, unknown>;
    expect(Object.keys(sections)).toEqual(expect.arrayContaining(['profile', 'consent']));

    await context.setOffline(true);
    await expect(page.getByText(/Ohne Verbindung entsteht die Datei/)).toBeVisible();
    const offline = await exportFile(page);
    await expect(
      page.getByText('Export aus den Daten auf diesem Gerät heruntergeladen.'),
    ).toBeVisible();
    expect(offline['exportedAt']).not.toBe(online['exportedAt']);
    expect({ ...offline, exportedAt: online['exportedAt'] }).toEqual(online);

    // Konto löschen geht offline nicht und sagt warum
    await expect(page.getByTestId('settings-delete-account')).toBeDisabled();
    await expect(page.getByText('Konto löschen geht nur mit Verbindung.')).toBeVisible();
    await context.setOffline(false);
    await expect(page.getByTestId('settings-delete-account')).toBeEnabled();
  });
});

test.describe('Konto löschen', () => {
  test('löscht nach doppelter Bestätigung alle Daten und das Konto beim Anmeldedienst', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'ein Wegwerfkonto je Lauf genügt');
    const { api, users } = await keycloakAdmin();
    const username = `loeschen-${Date.now()}`;
    const password = 'Loeschen-2026!';
    const created = await api.post(users, {
      data: {
        username,
        email: `${username}@example.org`,
        firstName: 'Lena',
        lastName: 'Löschen',
        enabled: true,
        emailVerified: true,
        credentials: [{ type: 'password', value: password, temporary: false }],
      },
    });
    expect(created.status()).toBe(201);

    // Erste Anmeldung mit Einwilligung, dann Einstellungen
    await page.goto('/oauth2/authorization/keycloak');
    await page.locator('#username').fill(username);
    await page.locator('#password').fill(password);
    await page.locator('#kc-login').click();
    await page.waitForURL((url) => url.pathname === '/consent');
    await page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ }).check();
    await page.getByRole('button', { name: /Bestätigen & fortfahren/ }).click();
    await page.waitForURL((url) => url.pathname === '/');
    await openSettings(page);
    expect(await localDatabases(page)).toHaveLength(1);

    // Erste Stufe: Folgen, zweite Stufe: Bestätigungswort
    await page.getByTestId('settings-delete-account').click();
    const first = page.getByRole('dialog');
    await expect(first).toContainText('Das lässt sich nicht rückgängig machen.');
    await first.getByRole('button', { name: 'Weiter' }).click();
    const second = page.getByRole('dialog', { name: 'Letzte Bestätigung' });
    const finalButton = second.getByRole('button', { name: 'Endgültig löschen' });
    await expect(finalButton).toBeDisabled();
    await second.getByRole('textbox').fill('LÖSCHEN');
    await finalButton.click();

    await page.waitForURL((url) => url.pathname === '/welcome');
    expect(await localDatabases(page)).toEqual([]);
    expect((await page.request.get('/api/account')).status()).toBe(401);
    const left = (await (
      await api.get(users, { params: { username, exact: 'true' } })
    ).json()) as [];
    expect(left).toEqual([]);
    await api.dispose();
  });
});
