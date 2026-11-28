import { type Page, type TestInfo } from '@playwright/test';

import { expect, expectAccessible, test } from './fixtures';
import { benchPlan, connectRivals } from './rivals-helpers';
import { person, synced } from './sessions';

/** Optional: Bildschirmfotos zum Vergleich mit den Artboards (`RIVALS_SCREENSHOTS=<ordner>`). */
const SHOTS = process.env['RIVALS_SCREENSHOTS'];

async function shot(page: Page, info: TestInfo, name: string): Promise<void> {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${info.project.name}.png` });
}

/**
 * Übersicht (#120, docs/04 §5.21): Alex und Sam sind verbunden, Alex startet ein Training. Sam sieht Alex in der Reihe
 * („gestartet“) und den Start im Verlauf, auch offline aus dem Lese-Cache; im Detail Wochenvergleich, Stummschalten
 * und Melden. Blockieren beendet die Verbindung und löscht den gemeinsamen Verlauf auf beiden Seiten; unter
 * „Blockierte Personen“ gibt Sam Alex wieder frei.
 */
test.describe('Kontrahenten-Übersicht (#120)', () => {
  test('zeigt Kontrahenten und Verlauf, schaltet stumm, meldet und blockiert', async ({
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

    // Übersicht: Alex mit Zustand „gestartet“, Start im Verlauf, Lesestand gesetzt
    await expect(async () => {
      await sam.goto('/rivals');
      await expect(sam.getByTestId('rival-history')).toContainText(
        `hat ein Training gestartet: ${plan}`,
        { timeout: 2_000 },
      );
    }).toPass({ timeout: 30_000 });
    const person1 = sam.getByTestId('rival-person').first();
    await expect(person1).toHaveAccessibleName(/gestartet/);
    await expectAccessible(sam);
    await shot(sam, info, 'kontrahenten');

    // Dashboard-Karte mit „Reagieren“
    await sam.goto('/');
    await expect(sam.getByTestId('home-rival-card')).toContainText(plan);
    await expect(sam.getByTestId('home-rival-react')).toBeVisible();
    await shot(sam, info, 'dashboard');

    // Offline: Übersicht aus dem Lese-Cache
    await sam.goto('/rivals');
    await expect(sam.getByTestId('rival-history')).toContainText(plan);
    await sam.context().setOffline(true);
    await sam.reload();
    await expect(sam.getByTestId('rival-overview-cached')).toBeVisible();
    await expect(sam.getByTestId('rival-history')).toContainText(plan);
    await sam.context().setOffline(false);

    // Detail: Woche, Stummschalten, Melden ohne Beenden
    await sam.goto('/rivals');
    await person1.click();
    await sam.getByTestId('rival-overview-details').click();
    await expect(sam).toHaveURL(/\/rivals\/[0-9a-f-]{36}$/);
    await expect(sam.getByTestId('rival-detail-week')).toBeVisible();
    await expect(sam.getByTestId('rival-detail-last')).toContainText(plan);
    await expectAccessible(sam);
    await shot(sam, info, 'kontrahent-detail');

    const mute = sam.getByRole('switch', { name: /Stummschalten/ });
    await mute.check();
    await expect(sam.getByRole('status').filter({ hasText: 'stumm geschaltet' })).toBeVisible();
    await synced(sam);
    await sam.reload();
    await expect(sam.getByRole('switch', { name: /Stummschalten/ })).toBeChecked();

    await sam.getByTestId('rival-detail-report').click();
    const report = sam.getByRole('dialog', { name: /melden$/ });
    await report.getByTestId('rival-report-name').click();
    await report.getByTestId('rival-report-end').uncheck();
    await expectAccessible(sam);
    await shot(sam, info, 'kontrahent-melden');
    await report.getByTestId('rival-report-send').click();
    await expect(
      sam.getByRole('status').filter({ hasText: 'deine Meldung ist eingegangen' }),
    ).toBeVisible();

    // Blockieren: Verbindung endet, gemeinsamer Verlauf auf beiden Seiten weg
    await sam.getByTestId('rival-detail-block').click();
    const block = sam.getByRole('dialog', { name: /blockieren\?$/ });
    await expect(block).toContainText('Euer gemeinsamer Verlauf wird gelöscht');
    await shot(sam, info, 'kontrahent-blockieren');
    await block.getByTestId('rival-end-confirm').click();
    await expect(sam).toHaveURL(/\/rivals$/);
    await expect(sam.getByTestId('rival-overview-empty')).toBeVisible();
    await expectAccessible(sam);
    await shot(sam, info, 'kontrahenten-leer');

    await alex.goto('/rivals');
    await expect(alex.getByTestId('rival-overview-empty')).toBeVisible();

    // Freigeben
    await sam.goto('/settings/rivals');
    await sam.getByTestId('rival-settings-blocked').click();
    await expect(sam).toHaveURL(/\/rivals\/blocked$/);
    await expect(sam.getByTestId('rival-blocked-row')).toHaveCount(1);
    await expectAccessible(sam);
    await sam.getByTestId('rival-blocked-unblock').click();
    await sam.getByRole('dialog').getByRole('button', { name: 'Freigeben' }).click();
    await expect(sam.getByTestId('rival-blocked-empty')).toBeVisible();

    await Promise.all([alex, sam].map((page) => page.context().close()));
  });
});
