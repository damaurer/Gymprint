import { type Page } from '@playwright/test';

import { expect, signedIn, test, waitForServiceWorker } from './fixtures';

test.use(signedIn);

/** Name der lokalen Datenbank der angemeldeten Person (#49). */
async function localDatabases(page: Page): Promise<string[]> {
  return page.evaluate(async () =>
    (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-')),
  );
}

/** Legt eine Operation direkt in der Warteschlange ab, wie sie eine Änderung offline hinterlässt. */
async function addPendingOperation(page: Page, name: string, add: boolean): Promise<void> {
  await page.evaluate(
    ([dbName, shouldAdd]) =>
      new Promise<void>((resolve, reject) => {
        const request = indexedDB.open(dbName as string);
        request.onerror = () => reject(request.error);
        request.onsuccess = () => {
          const db = request.result;
          const tx = db.transaction('outbox', 'readwrite');
          const outbox = tx.objectStore('outbox');
          if (shouldAdd)
            outbox.add({
              idempotencyKey: crypto.randomUUID(),
              entity: 'e2e-note',
              id: crypto.randomUUID(),
              op: 'CREATE',
              patch: {},
              fieldClock: {},
              clientTs: new Date().toISOString(),
              status: 'pending',
              attempts: 0,
            });
          else outbox.clear();
          tx.oncomplete = () => {
            db.close();
            resolve();
          };
          tx.onerror = () => reject(tx.error);
        };
      }),
    [name, add] as const,
  );
}

test.describe('Lokale Datenhaltung', () => {
  test('legt eine Datenbank je Person an und warnt beim Abmelden vor nicht übertragenen Änderungen', async ({
    page,
  }) => {
    await page.goto('/settings');
    await expect(page.getByRole('heading', { name: 'Speicher auf diesem Gerät' })).toBeVisible();
    await expect(page.getByText('Alle Änderungen sind übertragen.')).toBeVisible();

    await expect.poll(() => localDatabases(page)).toHaveLength(1);
    const [name] = await localDatabases(page);
    // Der Name verrät weder Benutzername noch Profil-ID
    expect(name).toMatch(/^gymprint-data-[0-9a-f]{32}$/);

    // Von außen geschrieben sieht Dexie die Änderung erst nach dem Neuladen (liveQuery beobachtet nur sich selbst).
    await addPendingOperation(page, name, true);
    await page.reload();
    await expect(
      page.getByText('Noch nicht übertragene Änderungen: 1', { exact: true }),
    ).toBeVisible();

    await page.getByRole('main').getByRole('button', { name: 'Abmelden' }).click();
    const dialog = page.getByRole('dialog', { name: 'Noch nicht alles übertragen' });
    await expect(dialog).toContainText('Noch nicht übertragene Änderungen: 1.');
    await dialog.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(page).toHaveURL(/\/settings$/);

    await addPendingOperation(page, name, false);
    await page.reload();
    await expect(page.getByText('Alle Änderungen sind übertragen.')).toBeVisible();
  });
});

/** Folge-Nummer des letzten Abgleichs aus der lokalen Datenbank, `null` vor der Erstbefüllung. */
async function syncedSeq(page: Page): Promise<number | null> {
  const [name] = await localDatabases(page);
  if (!name) return null;
  return page.evaluate(
    (dbName) =>
      new Promise<number | null>((resolve, reject) => {
        const request = indexedDB.open(dbName);
        request.onerror = () => reject(request.error);
        request.onsuccess = () => {
          const db = request.result;
          if (!db.objectStoreNames.contains('syncState')) {
            db.close();
            return resolve(null);
          }
          const get = db.transaction('syncState').objectStore('syncState').get('changes');
          get.onsuccess = () => {
            db.close();
            resolve((get.result as { seq: number } | undefined)?.seq ?? null);
          };
        };
      }),
    name,
  );
}

test.describe('Abgleich und Offline-Anzeige', () => {
  test('befüllt nach der Anmeldung, zeigt offline den Zustand und sperrt Online-Funktionen', async ({
    page,
    context,
  }) => {
    await page.goto('/');
    await expect(page.getByTestId('signed-in')).toBeVisible();
    // Erstbefüllung: Danach steht die Folge-Nummer des Servers in der lokalen Datenbank
    await expect.poll(() => syncedSeq(page)).not.toBeNull();
    const status = page.getByRole('status').filter({ hasText: 'Offline' });
    await expect(status).toHaveCount(0);
    // Nachgeladene Teile (Sheet, KI-Trainer) kommen offline aus dem Vorab-Cache des Service Workers
    await waitForServiceWorker(page);

    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();

    await page.getByRole('button', { name: /Offline – alles außer KI verfügbar/ }).click();
    const sheet = page.getByRole('dialog', { name: 'Abgleich' });
    await expect(sheet.getByRole('button', { name: 'Jetzt abgleichen' })).toBeDisabled();
    await expect(sheet.getByText('Abgleichen geht nur mit Verbindung.')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(sheet).toBeHidden();

    await page.getByRole('link', { name: 'KI-Trainer' }).first().click();
    await expect(
      page.getByRole('heading', { name: 'Der KI-Trainer braucht eine Verbindung' }),
    ).toBeVisible();

    await context.setOffline(false);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeHidden();
    await expect(
      page.getByRole('heading', { name: 'Der KI-Trainer braucht eine Verbindung' }),
    ).toBeHidden();
  });
});
