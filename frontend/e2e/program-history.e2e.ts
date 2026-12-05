import type { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';
import { person, synced } from './sessions';

/** Zwei Fassungen des Beispielprogramms (nur im Profil `dev`): Version 1 und Version 2. */
async function seedTwoVersions(page: Page): Promise<void> {
  await page.goto('/');
  await page.evaluate(async () => {
    const token = decodeURIComponent(
      document.cookie
        .split('; ')
        .find((part) => part.startsWith('XSRF-TOKEN='))
        ?.split('=')[1] ?? '',
    );
    for (const weekdays of [
      [1, 3, 5],
      [2, 4, 6],
    ]) {
      const response = await fetch('/api/dev/program', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
        body: JSON.stringify({ weekdays }),
      });
      if (!response.ok) throw new Error(`program ${response.status}`);
    }
  });
}

/**
 * Versionsverlauf (#110): Liste mit Herkunft und Zeitraum auch ohne Verbindung, Rückkehr zu Version 1 nach
 * Bestätigung (FA-PROG-18) als neue Version 3.
 */
test.describe('Programmverlauf (#110)', () => {
  test('zeigt den Verlauf offline und kehrt online zu einer früheren Version zurück', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await seedTwoVersions(page);
    await page.goto('/program');
    await synced(page);
    await page.getByTestId('program-history').click();
    await expect(page).toHaveURL(/\/program\/history$/);
    await expect(
      page.getByRole('heading', { level: 2, name: 'Verlauf deines Programms' }),
    ).toBeVisible();

    const entries = page.getByTestId('program-history-entry');
    await expect(entries).toHaveCount(2);
    await expect(entries.nth(0)).toContainText('Version 2');
    await expect(entries.nth(0)).toContainText('Aktiv');

    // Ohne Verbindung: lesen geht, zurückkehren nicht
    await page.context().setOffline(true);
    await entries.nth(1).click();
    await expect(page.getByTestId('program-history-explanation')).toContainText('Drei Tage');
    await expect(page.getByTestId('program-history-revert')).toBeDisabled();
    await page.context().setOffline(false);
    await expect(page.getByTestId('program-history-revert')).toBeEnabled();

    await page.getByTestId('program-history-revert').click();
    const dialog = page.getByRole('dialog', { name: 'Zu Version 1 zurückkehren?' });
    await expect(dialog).toContainText('Ein laufendes Training bleibt, wie es ist.');
    await dialog.getByRole('button', { name: 'Zurückkehren' }).click();
    await expect(page.getByText('Version 1 gilt wieder.')).toBeVisible();

    await expect(entries).toHaveCount(3);
    await expect(entries.nth(0)).toContainText('Version 3');
    await expect(entries.nth(0)).toContainText('Rückkehr zu Version 1');
  });
});

/** Planaktualisierung in der Administration (FA-ADM-09), mit vorgespielten Antworten wie admin-kpis.e2e.ts. */
test.describe('Planaktualisierung', () => {
  test.use(signedIn);
  test.use({ serviceWorkers: 'block' });

  test('zeigt Regeln mit Grenzen und speichert eine Änderung', async ({ page }) => {
    await page.route('/api/account', async (route) => {
      const response = await route.fetch();
      const account = (await response.json()) as { authorities: string[] };
      await route.fulfill({
        response,
        json: { ...account, authorities: [...account.authorities, 'ROLE_ADMIN'] },
      });
    });
    await page.route('/api/admin/overview', (route) =>
      route.fulfill({
        json: { areas: [{ key: 'program', openItems: 0 }], openItems: 0, keycloakConsoleUrl: null },
      }),
    );
    const rules = {
      nightStart: '01:00:00',
      nightEnd: '05:00:00',
      manualLimit: 10,
      validityDays: 14,
      maxExchangePercent: 34,
      acceptancePercent: 50,
      signals: Object.fromEntries(
        [
          'stagnation',
          'exceeded_targets',
          'low_fulfilment',
          'often_skipped',
          'often_replaced',
          'low_adherence',
          'frequent_moves',
          'long_unchanged',
          'low_rating',
        ].map((key) => [key, true]),
      ),
      thresholds: {
        stagnatingExercises: 2,
        exceedingExercises: 2,
        exceedSessions: 2,
        exceedReps: 3,
        minAdherencePercent: 60,
        adherenceWeeks: 2,
        minFulfilmentPercent: 70,
        replacedTimes: 3,
        moves: 3,
        unchangedWeeks: 8,
        maxRating: 2,
      },
    };
    let saved: unknown = null;
    await page.route('/api/admin/program-rules', async (route) => {
      if (route.request().method() === 'PUT') {
        saved = route.request().postDataJSON();
        const body = saved as { rules: typeof rules };
        await route.fulfill({
          json: { version: 1, rules: body.rules, defaults: rules, history: [] },
        });
        return;
      }
      await route.fulfill({ json: { version: 0, rules, defaults: rules, history: [] } });
    });

    await page.goto('/admin/plan-update');
    await expect(page.getByRole('heading', { level: 2, name: 'Planaktualisierung' })).toBeVisible();
    await expect(page.getByTestId('plan-update-manualLimit')).toHaveValue('10');
    await page.getByTestId('plan-update-manualLimit').fill('5');
    await page.getByTestId('plan-update-save').click();
    await expect(page.getByText('Gespeichert. Gilt ab dem nächsten Lauf.')).toBeVisible();
    expect((saved as { rules: { manualLimit: number } }).rules.manualLimit).toBe(5);
  });
});
