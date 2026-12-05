import { type Page } from '@playwright/test';

import { expect, expectAccessible, test } from './fixtures';
import { benchPlan, connectRivals } from './rivals-helpers';
import { person, synced } from './sessions';

/** Mitteilung im Verlauf der empfangenden Person, nach Neuladen (der Verlauf lädt nur beim Öffnen). */
async function feedShows(page: Page, text: string | RegExp): Promise<void> {
  await expect(async () => {
    await page.goto('/rivals');
    await expect(page.getByTestId('rival-feed')).toContainText(text, { timeout: 2_000 });
  }).toPass({ timeout: 30_000 });
}

/**
 * Reaktionen (#119, docs/04 §5.24): Alex startet ein Training, Sam reagiert im Verlauf über das Reaktionsblatt mit
 * genau dem Text, der bei Alex ankommt (Alex hat kein Geschlecht angegeben: neutrale Form). Ändern ersetzt die
 * Reaktion, offline geht sie über die Warteschlange, Zurücknehmen löscht sie.
 */
test.describe('Kontrahenten-Reaktionen (#119)', () => {
  test('reagiert auf einen Trainingsstart, ändert offline und nimmt zurück', async ({
    browser,
  }, info) => {
    test.slow();
    test.setTimeout(240_000);
    const alex = (await person(browser, info)).page;
    const sam = (await person(browser, info)).page;
    await connectRivals(alex, sam);

    const plan = await benchPlan(alex);
    await synced(alex);
    await alex.goto('/plans');
    await alex
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(alex).toHaveURL(/\/workout$/);
    await synced(alex);

    // Sam sieht den Start und öffnet das Reaktionsblatt
    await feedShows(sam, `hat ein Training gestartet: ${plan}`);
    await sam.getByTestId('rival-feed-react').first().click();
    const sheet = sam.getByRole('dialog', { name: 'Reaktion wählen' });
    await expect(sheet.getByTestId('rival-reaction-event')).toContainText(plan);
    await expect(sheet).toContainText(/Deine Reaktion · so kommt sie bei .+ an/i);
    const options = sheet.getByTestId('rival-reaction-option');
    await expect(options).toHaveCount(4);
    await expect(options.nth(3)).toContainText('Hol dir den Sieg!');
    await expectAccessible(sam);
    await sheet.screenshot({ path: info.outputPath('reaktionsblatt.png') });

    await options.filter({ hasText: 'Viel Erfolg!' }).click();
    await expect(sheet).toBeHidden();
    await expect(sam.getByRole('status').filter({ hasText: 'Gesendet' })).toBeVisible();
    await expect(sam.getByTestId('rival-feed-reaction')).toContainText('🍀 Viel Erfolg!');
    await synced(sam);

    // Bei Alex: „reagiert: 🍀 Viel Erfolg!“
    await feedShows(alex, 'reagiert: 🍀 Viel Erfolg!');
    await alex.screenshot({ path: info.outputPath('reaktion-empfangen.png') });

    // Offline ändern: Auswahl ist schon geladen, die Reaktion wartet in der Warteschlange
    await sam.getByTestId('rival-feed-react').first().click();
    await expect(sheet.getByRole('button', { name: /Viel Erfolg!/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await sam.context().setOffline(true);
    await sheet.getByRole('button', { name: /Ich komme auch!/ }).click();
    await expect(
      sam.getByRole('status').filter({ hasText: 'Wird gesendet, sobald du online bist' }),
    ).toBeVisible();
    await sam.context().setOffline(false);
    await synced(sam);
    await feedShows(alex, 'reagiert: 🏃 Ich komme auch!');
    await expect(alex.getByTestId('rival-feed')).not.toContainText('Viel Erfolg!');

    // Zurücknehmen
    await sam.goto('/rivals');
    await expect(sam.getByTestId('rival-feed-reaction')).toContainText('Ich komme auch!');
    await sam.getByTestId('rival-feed-react').first().click();
    await sheet.getByTestId('rival-reaction-withdraw').click();
    await expect(
      sam.getByRole('status').filter({ hasText: 'Reaktion zurückgenommen' }),
    ).toBeVisible();
    await synced(sam);
    // Alex hat sonst nichts bekommen: der Verlauf ist wieder leer
    await expect(async () => {
      await alex.goto('/rivals');
      await expect(alex.getByTestId('rival-feed-empty')).toBeVisible({ timeout: 2_000 });
    }).toPass({ timeout: 30_000 });

    await Promise.all([alex, sam].map((page) => page.context().close()));
  });
});
