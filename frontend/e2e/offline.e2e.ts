import { type Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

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
