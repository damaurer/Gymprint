import { expect, test } from './fixtures';
import { type Seed, person, seed } from './sessions';

/**
 * Statistik (#79): Kennzahlen, Karten mit Tabellenansicht, Zeitraum in der URL, neue Einheit ohne Neuladen
 * (Abnahmekriterium 22, Teil 2), Stand offline und Fortschritt je Übung. Einheiten legt der Test über die
 * Synchronisation an; jede Person ist neu, weil die Projekte parallel laufen.
 */

const DAY = 86_400_000;

function bench(id: string, daysAgo: number, weightKg: number): Seed {
  return {
    id,
    planName: 'Tag A · Push',
    startedAt: new Date(Date.now() - daysAgo * DAY - 2 * 3_600_000).toISOString(),
    exercises: [
      {
        slug: 'ex-bench-press',
        name: 'Bankdrücken LH',
        trackingType: 'reps_weight',
        sets: [
          { weightKg: 60, reps: 10, setType: 'warmup' },
          { weightKg, reps: 5 },
          { weightKg, reps: 5 },
        ],
      },
    ],
  };
}

test.describe('Statistik (#79)', () => {
  test('zeigt Kennzahlen und Karten, behält den Zeitraum und übernimmt neue Einheiten ohne Neuladen', async ({
    browser,
  }, info) => {
    const { page, device } = await person(browser, info);
    await seed(page, [
      bench(crypto.randomUUID(), 15, 80),
      bench(crypto.randomUUID(), 8, 82.5),
      bench(crypto.randomUUID(), 1, 85),
    ]);

    await page.goto('/statistics');
    await expect(page.getByTestId('kpi-sessions')).toContainText('3', { timeout: 20_000 });
    await expect(page.getByTestId('kpi-records')).toBeVisible();

    // Jede Karte: Überschrift, Kernaussage, Diagramm und Tabellenansicht derselben Reihe
    const frequency = page.getByTestId('card-frequency');
    await expect(frequency.getByRole('heading', { name: 'Häufigkeit' })).toBeVisible();
    await expect(frequency).toContainText('Trainings pro Woche, Ziel 1');
    await expect(frequency.getByRole('img')).toBeVisible();
    await frequency.getByRole('button', { name: 'Als Tabelle' }).click();
    await expect(frequency.locator('gp-data-table')).toContainText('KW');
    await expect(frequency.getByRole('img')).toBeHidden();
    await frequency.getByRole('button', { name: 'Als Diagramm' }).click();

    // Fortschritt je Übung mit der zuletzt trainierten Übung, Kennzahl passend zur Erfassungsart
    // Die Karte lädt erst, wenn ihr Platzhalter in den sichtbaren Bereich kommt (`@defer (on viewport)`)
    const progress = page.getByTestId('card-progress');
    await progress
      .or(page.getByTestId('card-progress-placeholder'))
      .first()
      .scrollIntoViewIfNeeded();
    await expect(progress).toContainText('Schwerstes Gewicht +5 kg seit', { timeout: 20_000 });
    // Auch die Bestleistungen laden erst im sichtbaren Bereich; die gewachsene Fortschrittskarte kann ihren
    // Platzhalter wieder hinausschieben (Tablet, #310)
    const records = page.getByTestId('card-records');
    await records.or(page.getByTestId('card-records-placeholder')).first().scrollIntoViewIfNeeded();
    await expect(records).toBeVisible();

    // Zeitraum in der URL, auch nach Neuladen
    await page.getByRole('button', { name: '3 M' }).click();
    await expect(page).toHaveURL(/[?&]period=3m/);
    await page.reload();
    await expect(page.getByRole('button', { name: '3 M' })).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('kpi-sessions')).toContainText('3', { timeout: 20_000 });

    // Abnahmekriterium 22 (Teil 2): Ein anderes Gerät speichert eine Einheit; sie erscheint ohne Neuladen
    const other = await device();
    await seed(await other.newPage(), [bench(crypto.randomUUID(), 0, 87.5)]);
    await other.close();
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await expect(page.getByTestId('kpi-sessions')).toContainText('4', { timeout: 20_000 });

    // Offline: zuletzt geladener Stand mit Datum
    await page.context().setOffline(true);
    await expect(page.getByTestId('statistics-asof')).toContainText('Stand vom');
    await expect(page.getByTestId('kpi-sessions')).toContainText('4');
    await page.context().setOffline(false);

    if (info.project.name.startsWith('desktop')) {
      await expect(
        page.getByRole('navigation', { name: 'Hauptnavigation' }).getByRole('link', {
          name: 'Statistik',
        }),
      ).toBeVisible();
    } else {
      await page.goto('/');
      await page.getByTestId('home-statistics').click();
      await expect(page).toHaveURL(/\/statistics$/);
    }
  });

  test('zeigt den Leerzustand ohne Training', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/statistics');
    await expect(page.getByRole('heading', { name: 'Noch keine Statistik' })).toBeVisible({
      timeout: 20_000,
    });
  });
});
