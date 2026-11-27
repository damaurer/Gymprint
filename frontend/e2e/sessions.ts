import { type Browser, type BrowserContext, type Page, type TestInfo } from '@playwright/test';

import { expect, signInOtherPerson } from './fixtures';

/**
 * Hilfen für Tests mit abgeschlossenen Einheiten (#75, #79): eine neue Person je Test (die Projekte laufen parallel),
 * Einheiten über die Synchronisation anlegen und auf die leere Warteschlange warten.
 */

export async function person(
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

export interface Seed {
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
export async function seed(page: Page, sessions: readonly Seed[]): Promise<void> {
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

/** Bis die Warteschlange der lokalen Datenbank leer ist (Abgleich nach dem Debounce). */
export async function synced(page: Page): Promise<void> {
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
