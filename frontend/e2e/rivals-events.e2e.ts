import { type Page } from '@playwright/test';

import { expect, expectAccessible, test } from './fixtures';
import { connectRivals } from './rivals-helpers';
import { type Seed, person, seed, synced } from './sessions';

const BENCH = 'Bankdrücken LH';

/** Frühere Einheit mit Bankdrücken 100 kg × 5 (eine Bestleistung wird erst ab zwei früheren mitgeteilt, FR-33). */
function bench(daysAgo: number): Seed {
  return {
    id: crypto.randomUUID(),
    planName: 'Tag A · Push',
    startedAt: new Date(Date.now() - daysAgo * 86_400_000).toISOString(),
    exercises: [
      {
        slug: 'ex-bench-press',
        name: BENCH,
        trackingType: 'reps_weight',
        sets: [{ weightKg: 100, reps: 5 }],
      },
    ],
  };
}

/** Plan mit Bankdrücken anlegen (Bibliothek erst spiegeln); liefert den Namen. */
async function benchPlan(page: Page): Promise<string> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
  const name = `Push ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(BENCH);
  const first = sheet.getByTestId('picker-list').getByRole('button').first();
  await expect(first).toContainText(BENCH);
  await first.click();
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return name;
}

/**
 * Mitteilungen (#118): Alex und Sam sind verbunden. Alex startet ein Training (Hinweis „Deine Kontrahenten wissen
 * Bescheid“) und stellt nach zwei früheren Trainings eine Bestleistung auf („Wird deinen Kontrahenten mitgeteilt“).
 * Sam sieht beides unter `/rivals`, die Bestleistung nach dem Sammelfenster von 60 Sekunden. Nie das Ende.
 */
test.describe('Kontrahenten-Mitteilungen (#118)', () => {
  test('teilt Trainingsstart und Bestleistung dem Kontrahenten mit', async ({ browser }, info) => {
    test.slow();
    test.setTimeout(240_000);
    const alex = (await person(browser, info)).page;
    const sam = (await person(browser, info)).page;
    await connectRivals(alex, sam);

    await seed(alex, [bench(9), bench(5)]);
    const plan = await benchPlan(alex);
    await synced(alex);

    // Noch nichts Neues
    await sam.goto('/rivals');
    await expect(sam.getByTestId('rival-feed-empty')).toBeVisible();
    await expectAccessible(sam);

    await alex.goto('/plans');
    await alex
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(alex).toHaveURL(/\/workout$/);
    await expect(alex.getByText('Deine Kontrahenten wissen Bescheid')).toBeVisible();

    // Satz über dem bisherigen Bestwert: im Band mit Hinweis auf die Mitteilung
    const active = alex.getByTestId('active-set');
    await expect(active.getByRole('spinbutton', { name: 'Gewicht' })).toHaveValue('100');
    await active.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' }).click();
    await alex.getByTestId('complete-set').click();
    await expect(alex.getByTestId('record-band')).toContainText('Neue Bestleistung');
    await expect(alex.getByTestId('record-rivals')).toContainText(
      'Wird deinen Kontrahenten mitgeteilt',
    );
    await synced(alex);

    // Start sofort, Bestleistung nach dem Sammelfenster
    await sam.reload();
    const feed = sam.getByTestId('rival-feed');
    await expect(feed).toContainText(`hat ein Training gestartet: ${plan}`);
    await expect(async () => {
      await sam.reload();
      await expect(sam.getByTestId('rival-feed')).toContainText(
        // 102,5 kg × 10 (Ziel des Plans): schwerstes Gewicht bei 10 Wiederholungen ohne früheren Wert, also nur das
        // geschätzte Maximum (FR-33, plausibel gegenüber 116,7 kg)
        `neue Bestleistung: ${BENCH}, geschätztes Maximum`,
        { timeout: 2_000 },
      );
    }).toPass({ timeout: 120_000 });
    await expect(sam.getByTestId('rival-feed')).not.toContainText(/beendet|Dauer/);
    await expectAccessible(sam);

    await Promise.all([alex, sam].map((page) => page.context().close()));
  });
});
