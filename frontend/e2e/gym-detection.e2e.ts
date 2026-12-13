import { type Page } from '@playwright/test';

import { expect, localRecord, test } from './fixtures';
import { person, synced } from './sessions';

/**
 * Aktuelles Gym und Gym im Training (#86, Abnahmekriterien 14 und 15). Der Standort ist simuliert: Ein Skript ersetzt
 * `navigator.geolocation` vor dem Laden der App, zählt die Abfragen und liefert den Standort aus `window.__gpGeo`
 * (in allen Browsern gleich, ohne Browserfreigabe). Jede Person ist neu, die Projekte laufen parallel.
 */

/** Gyms aus den Entwicklungsdaten (`dev-data-gyms`). */
const EHRENFELD = 'b7c1e0f0-0000-4000-8000-000000000001';
const SUEDSTADT = 'b7c1e0f0-0000-4000-8000-000000000002';

/** Wenige Meter neben Kraftwerk Köln Südstadt (50.9205, 6.959). */
const AT_SUEDSTADT = { latitude: 50.9207, longitude: 6.9591, accuracy: 25 };
/** Zwischen Iron Temple Köln und Iron-Temple Koeln e.V. (je etwa 70 m). */
const BETWEEN_IRON_TEMPLES = { latitude: 50.9364, longitude: 6.9279, accuracy: 20 };
/** In Köln, aber mehr als 5 km von jedem Gym (Rückwärtssuche des Stubs: Köln). */
const NO_GYM = { latitude: 50.99, longitude: 6.99, accuracy: 20 };

type Geo = { latitude: number; longitude: number; accuracy: number } | 'denied';

/** Ersetzt die Geolocation-API; `setGeo` ändert den Standort, `geoCalls` zählt die Abfragen seit dem Laden. */
async function simulateLocation(page: Page, geo: Geo): Promise<void> {
  await page.addInitScript((initial) => {
    const state = window as unknown as { __gpGeo: unknown; __gpGeoCalls: number };
    state.__gpGeo ??= initial;
    state.__gpGeoCalls = 0;
    const geolocation = {
      getCurrentPosition(success: PositionCallback, failure?: PositionErrorCallback | null) {
        state.__gpGeoCalls += 1;
        const value = state.__gpGeo as Geo;
        setTimeout(() => {
          if (value === 'denied')
            failure?.({
              code: 1,
              message: 'denied',
              PERMISSION_DENIED: 1,
              POSITION_UNAVAILABLE: 2,
              TIMEOUT: 3,
            } as GeolocationPositionError);
          else
            success({
              coords: {
                ...value,
                altitude: null,
                altitudeAccuracy: null,
                heading: null,
                speed: null,
              },
              timestamp: Date.now(),
            } as unknown as GeolocationPosition);
        }, 20);
      },
      watchPosition() {
        throw new Error('watchPosition ist nicht erlaubt (#86)');
      },
      clearWatch() {
        /* nie benutzt */
      },
    };
    Object.defineProperty(navigator, 'geolocation', { value: geolocation, configurable: true });
  }, geo);
}

function geoCalls(page: Page): Promise<number> {
  return page.evaluate(() => (window as unknown as { __gpGeoCalls: number }).__gpGeoCalls);
}

/** Zeichnet die Umkreisabfragen beim Server auf (Netzwerkprotokoll). */
function nearbyRequests(page: Page): string[] {
  const bodies: string[] = [];
  page.on('request', (request) => {
    if (request.url().endsWith('/api/gyms/nearby')) bodies.push(request.postData() ?? '');
  });
  return bodies;
}

/** Gym-Erkennung in den Einstellungen einschalten (Erklärtext, dann Zustimmung). */
async function allowDetection(page: Page): Promise<void> {
  await page.goto('/settings/gym');
  const toggle = page.getByRole('switch', { name: /Gym automatisch erkennen/ });
  await toggle.click();
  const dialog = page.getByRole('dialog', { name: 'Gym automatisch erkennen?' });
  await expect(dialog).toContainText('Der Standort wird nicht gespeichert');
  await dialog.getByRole('button', { name: 'Zustimmen' }).click();
  await expect(dialog).toBeHidden();
  // Die Erkennung startet sofort und kann schon die Auswahl öffnen; dahinter ist der Schalter für die
  // Bedienungshilfen verborgen (Bottom Sheet auf dem Smartphone), steht aber auf an
  await expect(
    page.getByRole('switch', { name: /Gym automatisch erkennen/, includeHidden: true }),
  ).toBeChecked();
}

async function openGym(page: Page, id: string, name: string): Promise<void> {
  await page.goto(`/gyms/${id}`);
  await expect(page.getByTestId('gym-page').getByRole('heading', { level: 2, name })).toBeVisible();
}

test.describe('Aktuelles Gym (#86)', () => {
  test('Abnahmekriterium 14: Standort des Anbieters ohne Rückfrage, lokal ohne Serveranfrage', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, AT_SUEDSTADT);
    const nearby = nearbyRequests(page);

    // Anbieter Kraftwerk hinterlegen; der Spiegel holt danach alle Standorte
    await openGym(page, EHRENFELD, 'Kraftwerk Köln Ehrenfeld');
    await page.getByRole('button', { name: 'Anbieter hinterlegen' }).click();
    await synced(page);
    await expect
      .poll(() => localRecord(page, 'gym', SUEDSTADT), { timeout: 15_000 })
      .not.toBeNull();

    await allowDetection(page);
    await page.goto('/');
    const chip = page.getByTestId('gym-chip');
    await expect(chip).toHaveText(/Kraftwerk Köln Südstadt/);
    // Ohne Rückfrage: weder Auswahl noch Hinweis
    await expect(page.getByRole('dialog', { name: 'Gym wählen' })).toBeHidden();
    await expect(page.getByText('Erkannt:')).toBeHidden();
    expect(nearby).toEqual([]);

    // Koordinaten liegen nirgends in der lokalen Datenbank
    const stored = await page.evaluate(async () => {
      const dump: string[] = [];
      for (const { name } of await indexedDB.databases()) {
        if (!name?.startsWith('gymprint-data-')) continue;
        const db = await new Promise<IDBDatabase>((resolve, reject) => {
          const request = indexedDB.open(name);
          request.onsuccess = () => resolve(request.result);
          request.onerror = () => reject(request.error);
        });
        for (const store of ['meta', 'outbox', 'active-workout'])
          if (db.objectStoreNames.contains(store))
            dump.push(
              JSON.stringify(
                await new Promise((resolve) => {
                  const request = db.transaction(store).objectStore(store).getAll();
                  request.onsuccess = () => resolve(request.result);
                }),
              ),
            );
        db.close();
      }
      return dump.join('\n');
    });
    expect(stored).toContain(SUEDSTADT);
    expect(stored).not.toContain('50.9207');
    expect(stored).not.toContain('6.9591');
  });

  test('Abnahmekriterium 14: ohne Zustimmung ist das feste Gym vorausgewählt und mit einem Tippen änderbar', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, AT_SUEDSTADT);
    await openGym(page, EHRENFELD, 'Kraftwerk Köln Ehrenfeld');
    await page.getByRole('button', { name: 'Als festes Gym hinterlegen' }).click();
    await synced(page);

    await page.goto('/');
    const chip = page.getByTestId('gym-chip');
    await expect(chip).toHaveText(/Kraftwerk Köln Ehrenfeld/);
    await chip.click();
    const sheet = page.getByRole('dialog', { name: 'Gym wählen' });
    await expect(sheet.getByRole('heading', { name: 'Festes Gym' })).toBeVisible();
    await sheet.getByRole('button', { name: 'Ohne Gym trainieren' }).click();
    await expect(chip).toHaveText(/Ohne Gym/);
    expect(await geoCalls(page)).toBe(0);
  });

  test('bietet bei mehreren Gyms am Standort eine Auswahl an und fragt dafür den Server', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, BETWEEN_IRON_TEMPLES);
    const nearby = nearbyRequests(page);
    await allowDetection(page);

    const sheet = page.getByRole('dialog', { name: 'Gym wählen' });
    await expect(sheet.getByRole('heading', { name: 'In der Nähe' })).toBeVisible();
    await expect(sheet.getByRole('button', { name: /Iron Temple Köln/ })).toBeVisible();
    await expect(sheet.getByRole('button', { name: /Iron-Temple Koeln e\.V\./ })).toBeVisible();
    expect(nearby).toHaveLength(1);
    // Nur gerundet (drei Nachkommastellen)
    expect(JSON.parse(nearby[0]!)).toMatchObject({ latitude: 50.936, longitude: 6.928 });
    await sheet.getByRole('button', { name: /Iron Temple Köln/ }).click();
    await expect(sheet).toBeHidden();
    // Erst neu laden, wenn die Wahl in IndexedDB steht; sonst kann das Neuladen sie überholen
    await expect
      .poll(async () => (await localRecord(page, 'meta', 'currentGym'))?.['value'])
      .toMatchObject({ name: 'Iron Temple Köln' });

    // Beim nächsten Öffnen bleibt die Wahl ohne erneute Auswahl
    await page.goto('/');
    await expect(page.getByTestId('gym-chip')).toHaveText(/Iron Temple Köln/);
    await expect.poll(() => geoCalls(page)).toBe(1);
    await expect(page.getByTestId('gym-chip')).not.toHaveAttribute('aria-busy', 'true', {
      timeout: 15_000,
    });
    await expect(page.getByRole('dialog', { name: 'Gym wählen' })).toBeHidden();
  });

  test('bietet ohne Treffer „Gym hier anlegen“ mit dem Standort als Koordinaten an', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, NO_GYM);
    await allowDetection(page);

    const toast = page.getByText('Kein bekanntes Gym in der Nähe.');
    await expect(toast).toBeVisible();
    await page.getByRole('button', { name: 'Gym hier anlegen' }).click();
    await expect(page).toHaveURL(/\/gyms\/new\?here=1$/);
    await expect(page.getByText('Standort übernommen.', { exact: false })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Standort nicht verwenden' })).toBeVisible();
    // Der Standort der Bestimmung genügt, keine zweite Abfrage
    expect(await geoCalls(page)).toBe(1);
  });

  test('erklärt eine abgelehnte Freigabe; nach dem Widerruf gibt es keine Abfragen mehr', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, 'denied');
    await allowDetection(page);
    await expect(page.getByTestId('gym-detect-blocked')).toContainText(
      'Standortfreigabe abgelehnt',
    );

    await page.getByRole('switch', { name: /Gym automatisch erkennen/ }).click();
    await expect(page.getByRole('switch', { name: /Gym automatisch erkennen/ })).not.toBeChecked();
    await expect(page.getByTestId('gym-detect-blocked')).toBeHidden();

    await page.reload();
    await expect(page.getByRole('switch', { name: /Gym automatisch erkennen/ })).not.toBeChecked();
    await page.goto('/');
    await expect(page.getByTestId('gym-chip')).toBeVisible();
    // Auch beim Zurückkehren in die App nicht
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await page.waitForTimeout(500);
    expect(await geoCalls(page)).toBe(0);
  });
});

test.describe('Gym im Training (#86)', () => {
  test('Abnahmekriterium 15: ohne Gym starten und abschließen, Hinweis einmal je Training', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await simulateLocation(page, NO_GYM);
    // Plan mit einer Übung aus dem Grundbestand
    await page.goto('/exercises');
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
      timeout: 30_000,
    });
    const plan = `Gym ${Date.now().toString(36)}`;
    await page.goto('/plans/new');
    await page.getByTestId('plan-name').fill(plan);
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await page.getByTestId('plan-add-exercise').click();
    const picker = page.getByRole('dialog', { name: 'Übung hinzufügen' });
    await picker.getByRole('searchbox', { name: 'Übungen suchen' }).fill('Bankdrücken');
    const first = picker.getByTestId('picker-list').getByTestId('picker-row').first();
    await expect(first).toContainText('Bankdrücken');
    await first.click();
    await picker.getByTestId('picker-done').click();
    await page.getByTestId('plan-save').click();
    await expect(page).toHaveURL(/\/plans$/);

    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    const notice = page.getByTestId('training-notice');
    await expect(notice).toContainText('Ohne Gym: Ausführbarkeit nicht geprüft');
    await expect(page.getByTestId('gym-chip')).toHaveText(/Ohne Gym/);
    await notice.getByRole('button', { name: 'Verstanden' }).click();
    await expect(notice).toBeHidden();

    // Nach dem Neuladen bleibt der Hinweis weg (einmal je Training)
    await page.getByTestId('complete-set').click();
    await expect(page.getByTestId('confirm-band')).toBeVisible();
    await synced(page);
    await page.reload();
    await expect(page.getByTestId('complete-set')).toBeVisible();
    await expect(page.getByTestId('training-notice')).toBeHidden();

    // Offene Sätze bleiben offen: „Beenden“ in der Kopfzeile
    await page.getByTestId('workout-end').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training speichern' })
      .click();
    await expect(page).toHaveURL(/\/result\/([0-9a-f-]{36})$/);
    const sessionId = /\/result\/([0-9a-f-]{36})$/.exec(page.url())![1]!;
    await synced(page);
    // Gespeichert wird „ohne Gym“; der Standort spielt ohne Zustimmung keine Rolle
    await expect
      .poll(async () => {
        const session = await localRecord(page, 'workout-session', sessionId);
        return session && { gymId: session['gymId'] ?? null, gymSource: session['gymSource'] };
      })
      .toEqual({ gymId: null, gymSource: 'none' });
    expect(await geoCalls(page)).toBe(0);
  });
});
