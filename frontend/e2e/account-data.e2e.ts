import { readFile } from 'node:fs/promises';

import { type Download, type Page } from '@playwright/test';

import {
  expect,
  keycloakAdmin,
  localDatabases,
  signedIn,
  syncedSeq,
  test,
  waitForServiceWorker,
} from './fixtures';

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

test.describe('Daten importieren', () => {
  test.use(signedIn);

  test('zeigt eine Vorschau, importiert einen Plan und legt ihn beim zweiten Mal nicht doppelt an', async ({
    page,
    context,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'nur ein Projekt je Konto');
    await openSettings(page);
    const name = `Import ${Date.now()}`;
    const file = {
      name: 'gymprint-export.json',
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify({
          format: 'gymprint-export',
          schemaVersion: 1,
          exportedAt: new Date().toISOString(),
          sections: {
            plans: {
              plan: [
                {
                  id: crypto.randomUUID(),
                  name,
                  description: null,
                  tags: [],
                  origin: 'own',
                  archived: false,
                  exercises: [],
                },
              ],
            },
          },
        }),
      ),
    };

    await page.getByTestId('settings-import-file').setInputFiles(file);
    const preview = page.getByTestId('settings-import-preview');
    await expect(preview).toContainText('Übernommen werden: 1 Pläne');
    await expect(preview).toContainText('Kontrahenten-Verbindungen, Einwilligungen');
    await page.getByTestId('settings-import-apply').click();
    await expect(page.getByTestId('settings-import-done')).toContainText('Importiert: 1 Pläne');

    // Derselbe Import noch einmal: schon vorhanden, nichts zu importieren
    await page.getByTestId('settings-import-file').setInputFiles(file);
    await expect(preview).toContainText('Schon vorhanden: 1 Pläne');
    await expect(page.getByTestId('settings-import-apply')).toBeDisabled();

    // Ungültige Dateien werden mit Grund abgelehnt
    await page.getByRole('button', { name: 'Abbrechen' }).click();
    await page.getByTestId('settings-import-file').setInputFiles({
      name: 'x.json',
      mimeType: 'application/json',
      buffer: Buffer.from('{"a":1}'),
    });
    await expect(page.getByRole('alert')).toContainText('Dieses Dateiformat kennt Gymprint nicht');

    // Ohne Verbindung gesperrt, mit Grund
    await context.setOffline(true);
    await expect(page.getByTestId('settings-import')).toBeDisabled();
    await expect(page.getByText('Importieren geht nur mit Verbindung.')).toBeVisible();
    await context.setOffline(false);

    await page.goto('/plans');
    await expect(page.getByText(name)).toBeVisible();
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
