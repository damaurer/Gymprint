import { expect, test } from './fixtures';
import { type Seed, person, seed, synced } from './sessions';

/**
 * Trainingshistorie (#75): Liste, Detail, Korrektur offline mit Abgleich auf ein zweites Gerät, Löschen und eine
 * lange Liste. Einheiten legt der Test über die Synchronisation an (wie ein abgeschlossenes Training eines anderen
 * Geräts); jede Person ist neu, weil die Projekte parallel laufen.
 */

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

test.describe('Trainingshistorie (#75)', () => {
  test('zeigt Einheiten mit passenden Kennzahlen, korrigiert offline und gleicht auf ein zweites Gerät ab', async ({
    browser,
  }, info) => {
    // Zwei Geräte, Offline-Korrektur und Abgleich: braucht mehr als die üblichen 30 s (#297)
    test.slow();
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

  test(
    'bleibt mit 500 Einheiten flüssig und lädt beim Scrollen nach',
    { tag: '@zeitkritisch' },
    async ({ browser }, info) => {
      test.setTimeout(120_000);
      const { page } = await person(browser, info);
      const start = Date.UTC(2026, 10, 20, 17);
      // Älteste zuerst, wie ein Gerät abschließt: Kommt eine frühere Einheit nach späteren an, rechnet der Server deren
      // Bestleistungen neu (recalculateLater, #79); rückwärts angelegt wären das 500 × 500 Neuberechnungen.
      await seed(
        page,
        Array.from({ length: 500 }, (_, index) => ({
          ...push(
            crypto.randomUUID(),
            new Date(start - (499 - index) * 86_400_000).toISOString(),
            80,
          ),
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
          // Mit Bottom-Navigation scrollt die Spalte im Rahmen, sonst das Dokument
          const column = document.querySelector('[data-gp-scroller]');
          column?.scrollTo(0, column.scrollHeight);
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
    },
  );
});
