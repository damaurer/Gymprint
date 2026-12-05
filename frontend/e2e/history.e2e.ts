import { type Browser, type BrowserContext, type Page, type TestInfo } from '@playwright/test';

import { expect, signInOtherPerson, test } from './fixtures';

/**
 * Trainingshistorie (#75): Liste, Detail, Korrektur offline mit Abgleich auf ein zweites Gerät, Löschen und eine
 * lange Liste. Einheiten legt der Test über die Synchronisation an (wie ein abgeschlossenes Training eines anderen
 * Geräts); jede Person ist neu, weil die Projekte parallel laufen.
 */

async function person(
  browser: Browser,
  info: TestInfo,
): Promise<{ page: Page; device: () => Promise<BrowserContext> }> {
  const other = await signInOtherPerson(browser);
  const storageState = await other.context.storageState();
  await other.context.close();
  const {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
  } = info.project.use;
  const options = {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
  };
  const device = () => browser.newContext({ ...options, storageState });
  const context = await device();
  return { page: await context.newPage(), device };
}

interface Seed {
  readonly id: string;
  readonly planName: string;
  readonly startedAt: string;
  readonly exercises: readonly {
    slug: string;
    name: string;
    trackingType: string;
    sets: Record<string, unknown>[];
  }[];
}

/** Legt Einheiten über `POST /api/sync/push` an (je Aufruf höchstens 200), wie es ein Gerät beim Abschluss tut. */
async function seed(page: Page, sessions: readonly Seed[]): Promise<void> {
  await page.goto('/');
  await page.evaluate(async (all) => {
    const token = decodeURIComponent(
      document.cookie
        .split('; ')
        .find((part) => part.startsWith('XSRF-TOKEN='))
        ?.split('=')[1] ?? '',
    );
    const library = (await (await fetch('/api/exercises/library')).json()) as {
      exercises: { id: string; slug: string }[];
    };
    const ids = new Map(library.exercises.map((exercise) => [exercise.slug, exercise.id]));
    const operations = all.map((session) => ({
      idempotencyKey: crypto.randomUUID(),
      entity: 'workout-session',
      id: session.id,
      op: 'CREATE',
      clientTs: new Date().toISOString(),
      patch: {
        planName: session.planName,
        startedAt: session.startedAt,
        endedAt: new Date(Date.parse(session.startedAt) + 56 * 60_000).toISOString(),
        exercises: session.exercises.map((exercise) => ({
          id: crypto.randomUUID(),
          exerciseId: ids.get(exercise.slug),
          exerciseName: exercise.name,
          trackingType: exercise.trackingType,
          sets: exercise.sets.map((set, position) => ({
            id: crypto.randomUUID(),
            position,
            ...set,
          })),
        })),
      },
    }));
    for (let start = 0; start < operations.length; start += 200) {
      const response = await fetch('/api/sync/push', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
        body: JSON.stringify({ operations: operations.slice(start, start + 200) }),
      });
      const body = (await response.json()) as { results: { status: string }[] };
      if (!response.ok || body.results.some((result) => result.status !== 'APPLIED'))
        throw new Error(`push ${response.status}`);
    }
  }, sessions);
}

const BENCH = 'Bankdrücken LH';

function push(id: string, startedAt: string, weightKg: number): Seed {
  return {
    id,
    planName: 'Tag A · Push',
    startedAt,
    exercises: [
      {
        slug: 'ex-bench-press',
        name: BENCH,
        trackingType: 'reps_weight',
        sets: [
          { weightKg: 60, reps: 10, setType: 'warmup' },
          { weightKg, reps: 5 },
        ],
      },
      {
        slug: 'ex-plank',
        name: 'Unterarmstütz',
        trackingType: 'hold_time',
        sets: [{ durationSeconds: 90 }, { durationSeconds: 75 }],
      },
      {
        slug: 'ex-treadmill-intervals',
        name: 'Laufband',
        trackingType: 'endurance',
        sets: [{ durationSeconds: 1930, distanceMeters: 5200 }],
      },
    ],
  };
}

/** Bis die Warteschlange der lokalen Datenbank leer ist (Abgleich nach dem Debounce). */
async function synced(page: Page): Promise<void> {
  await expect
    .poll(
      () =>
        page.evaluate(async () => {
          let count = 0;
          for (const { name } of await indexedDB.databases()) {
            if (!name?.startsWith('gymprint-data-')) continue;
            const db = await new Promise<IDBDatabase>((resolve, reject) => {
              const request = indexedDB.open(name);
              request.onsuccess = () => resolve(request.result);
              request.onerror = () => reject(request.error);
            });
            if (db.objectStoreNames.contains('outbox'))
              count += await new Promise<number>((resolve, reject) => {
                const request = db.transaction('outbox').objectStore('outbox').count();
                request.onsuccess = () => resolve(request.result);
                request.onerror = () => reject(request.error);
              });
            db.close();
          }
          return count;
        }),
      { timeout: 20_000 },
    )
    .toBe(0);
}

test.describe('Trainingshistorie (#75)', () => {
  test('zeigt Einheiten mit passenden Kennzahlen, korrigiert offline und gleicht auf ein zweites Gerät ab', async ({
    browser,
  }, info) => {
    const { page, device } = await person(browser, info);
    const older = crypto.randomUUID();
    const newer = crypto.randomUUID();
    await seed(page, [
      push(older, '2026-10-29T17:00:00.000Z', 80),
      push(newer, '2026-11-11T17:00:00.000Z', 85),
    ]);

    // Abnahmekriterium 1 und 20 (Teil Historie): beide Einheiten, Plank und Laufband mit Zeit und Distanz
    await page.goto('/history');
    const entries = page.getByTestId('history-entry');
    await expect(entries).toHaveCount(2, { timeout: 20_000 });
    await expect(page.getByRole('heading', { name: 'November 2026' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Oktober 2026' })).toBeVisible();
    await expect(entries.first()).toContainText('Tag A · Push');
    await expect(entries.first()).toContainText('56 Min.');
    await entries.first().getByRole('link').click();
    await expect(page).toHaveURL(new RegExp(`/history/${newer}$`));
    const exercises = page.getByTestId('history-exercise');
    await expect(exercises.nth(1).getByTestId('history-set')).toHaveText(['1:30', '1:15']);
    await expect(exercises.nth(2).getByTestId('history-set')).toHaveText(['32:10 · 5,2 km']);
    await expect(page.getByTestId('history-distance')).toContainText('5,2 km');
    await expect(page.getByTestId('history-record').first()).toContainText(BENCH);

    // Zweites Gerät sieht dieselbe Bestleistung
    const other = await device();
    const second = await other.newPage();
    await second.goto(`/history/${newer}`);
    await expect(second.getByTestId('history-record').first()).toContainText('85 kg', {
      timeout: 20_000,
    });

    // Offline korrigieren: 85 kg waren falsch, es waren 75 kg; die Bestleistung entfällt sofort
    await page.context().setOffline(true);
    await exercises.first().getByRole('button', { name: 'Satz 1 korrigieren: 85 × 5' }).click();
    const sheet = page.getByRole('dialog', { name: 'Satz 1 korrigieren' });
    const weight = sheet.getByRole('spinbutton', { name: 'Gewicht' });
    await weight.fill('75');
    await weight.blur();
    await sheet.getByTestId('set-edit-save').click();
    await expect(exercises.first().getByTestId('history-set')).toHaveText(['60 × 10', '75 × 5']);
    await expect(page.getByTestId('history-record').filter({ hasText: BENCH })).toHaveCount(0);
    await expect(page.getByTestId('history-local')).toBeVisible();

    // Satz hinzufügen, ebenfalls offline
    await exercises.nth(1).getByTestId('history-add-set').click();
    await page.getByRole('dialog').getByTestId('set-edit-save').click();
    await expect(exercises.nth(1).getByTestId('history-set')).toHaveText(['1:30', '1:15', '1:15']);

    // Nach dem Abgleich rechnet der Server; das zweite Gerät bekommt die Korrektur
    await page.context().setOffline(false);
    await synced(page);
    await expect(page.getByTestId('history-local')).toBeHidden({ timeout: 20_000 });
    await expect(page.getByTestId('history-record').filter({ hasText: BENCH })).toHaveCount(0);
    await second.reload();
    const secondExercises = second.getByTestId('history-exercise');
    await expect(secondExercises.first().getByTestId('history-set')).toHaveText(
      ['60 × 10', '75 × 5'],
      { timeout: 20_000 },
    );
    await expect(secondExercises.nth(1).getByTestId('history-set')).toHaveCount(3);
    await expect(second.getByTestId('history-record').filter({ hasText: BENCH })).toHaveCount(0);

    // Löschen mit Bestätigung; verschwindet auf beiden Geräten
    await page.goto(`/history/${older}`);
    await page.getByTestId('history-delete').click();
    await page
      .getByRole('dialog', { name: 'Einheit löschen?' })
      .getByRole('button', { name: 'Löschen' })
      .click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(entries).toHaveCount(1);
    await synced(page);
    await second.goto('/history');
    await expect(second.getByTestId('history-entry')).toHaveCount(1, { timeout: 20_000 });
    await other.close();
  });

  test('bleibt mit 500 Einheiten flüssig und lädt beim Scrollen nach', async ({
    browser,
  }, info) => {
    test.setTimeout(120_000);
    const { page } = await person(browser, info);
    const start = Date.UTC(2026, 10, 20, 17);
    await seed(
      page,
      Array.from({ length: 500 }, (_, index) => ({
        ...push(crypto.randomUUID(), new Date(start - index * 86_400_000).toISOString(), 80),
      })),
    );

    await page.goto('/history');
    await expect(page.getByTestId('history-count')).toHaveText('500 Einheiten', {
      timeout: 30_000,
    });
    const entries = page.getByTestId('history-entry');
    await expect(entries).toHaveCount(30);

    // Ans Ende scrollen lädt die nächsten Einträge, ohne dass die Seite hängt
    const longest = await page.evaluate(async () => {
      let worst = 0;
      for (let round = 0; round < 5; round++) {
        const before = performance.now();
        window.scrollTo(0, document.body.scrollHeight);
        await new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve, 200)));
        worst = Math.max(worst, performance.now() - before - 200);
      }
      return worst;
    });
    expect(await entries.count()).toBeGreaterThan(30);
    expect(longest).toBeLessThan(500);
    await page.getByTestId('history-entry').first().getByRole('link').click();
    await expect(page.getByTestId('history-detail')).toBeVisible();
  });
});
