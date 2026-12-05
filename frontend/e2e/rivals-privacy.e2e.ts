import { type Page } from '@playwright/test';

import { expect, test } from './fixtures';
import { benchPlan, connectRivals } from './rivals-helpers';
import { person, synced } from './sessions';

/** Mitteilung im Verlauf, nach Neuladen (der Verlauf lädt nur beim Öffnen). */
async function feedShows(page: Page, text: string | RegExp): Promise<void> {
  await expect(async () => {
    await page.goto('/rivals');
    await expect(page.getByTestId('rival-history')).toContainText(text, { timeout: 2_000 });
  }).toPass({ timeout: 30_000 });
}

/** Training mit einem neuen Plan starten; liefert den Namen des Plans. */
async function startWorkout(page: Page): Promise<string> {
  const plan = await benchPlan(page);
  await synced(page);
  await page.goto('/plans');
  await page
    .getByTestId('plan-list')
    .getByRole('link', { name: `${plan} starten` })
    .click();
  await expect(page).toHaveURL(/\/workout$/);
  await synced(page);
  return plan;
}

/**
 * Widerruf aus Sicht beider Seiten (#122, E-71, docs/02 §3.8a): Alex und Sam sind verbunden, Sam reagiert auf den
 * Start von Alex und startet selbst ein Training. Nach Sams Widerruf sind bei Alex Sams Mitteilung, Sams Reaktion und
 * die Verbindung verschwunden; Sam landet bei der Einwilligung und sieht nach erneutem Einschalten nichts Altes.
 */
test.describe('Kontrahenten: Widerruf aus Sicht beider Seiten (#122)', () => {
  test('entfernt eigene Mitteilungen, Reaktionen und Verbindungen auch beim Kontrahenten', async ({
    browser,
  }, info) => {
    test.slow();
    test.setTimeout(300_000);
    const alex = (await person(browser, info)).page;
    const sam = (await person(browser, info)).page;
    await connectRivals(alex, sam);

    // Alex startet, Sam reagiert
    const alexPlan = await startWorkout(alex);
    await feedShows(sam, `hat ein Training gestartet: ${alexPlan}`);
    await sam.getByTestId('rival-react').first().click();
    const sheet = sam.getByRole('dialog', { name: 'Reaktion wählen' });
    await sheet.getByTestId('rival-reaction-option').filter({ hasText: 'Viel Erfolg!' }).click();
    await expect(sheet).toBeHidden();
    await synced(sam);

    // Sam startet selbst; Alex sieht beides
    const samPlan = await startWorkout(sam);
    await feedShows(alex, `hat ein Training gestartet: ${samPlan}`);
    await expect(alex.getByTestId('rival-history-reactions')).toContainText(': 🍀 Viel Erfolg!');
    await expect(alex.getByTestId('rival-person')).toHaveCount(1);

    // Sam widerruft
    await sam.goto('/settings/rivals');
    await sam.getByTestId('rival-settings-revoke').click();
    const revoke = sam.getByRole('dialog', { name: 'Einwilligung widerrufen?' });
    await revoke.getByTestId('rival-revoke-confirm').click();
    await expect(sam.getByTestId('rival-settings-off')).toBeVisible();

    // Sicht von Alex: keine Mitteilung, keine Reaktion und keine Verbindung von Sam mehr
    await expect(async () => {
      await alex.goto('/rivals');
      await expect(alex.getByTestId('rival-overview-empty')).toBeVisible({ timeout: 2_000 });
    }).toPass({ timeout: 30_000 });
    await expect(alex.getByTestId('rival-person')).toHaveCount(0);
    await expect(alex.locator('body')).not.toContainText(samPlan);
    await expect(alex.locator('body')).not.toContainText('Viel Erfolg!');

    // Sicht von Sam: ohne Einwilligung zurück zum Einschalten
    await sam.goto('/rivals');
    await expect(sam).toHaveURL(/\/rivals\/consent$/);

    await Promise.all([alex, sam].map((page) => page.context().close()));
  });
});
