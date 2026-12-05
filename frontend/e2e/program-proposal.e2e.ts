import type { Page } from '@playwright/test';

import { expect, test } from './fixtures';
import { person } from './sessions';

/** Beispielprogramm (Profil `dev`) und ein offener Vorschlag dazu: Austausch an Tag A, Steigerung an Tag C. */
async function seedProposal(page: Page): Promise<void> {
  await page.goto('/');
  await page.evaluate(async () => {
    const token = decodeURIComponent(
      document.cookie
        .split('; ')
        .find((part) => part.startsWith('XSRF-TOKEN='))
        ?.split('=')[1] ?? '',
    );
    const headers = { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token };
    const program = await fetch('/api/dev/program', {
      method: 'POST',
      headers,
      body: JSON.stringify({ weekdays: [1, 3, 5] }),
    });
    if (!program.ok) throw new Error(`program ${program.status}`);
    const proposal = await fetch('/api/dev/program/proposal', { method: 'POST', headers });
    if (!proposal.ok) throw new Error(`proposal ${proposal.status}`);
  });
}

/**
 * Planvorschlag entscheiden (#108, docs/04 §5.16): Hinweis auf der Startseite, Vergleich je Tag, Auswahl per Tastatur
 * (←/→, Leertaste), Teilannahme und Ablehnen mit Grund. Desktop zeigt die Erklärung dauerhaft.
 */
test.describe('Planvorschlag (#108)', () => {
  test('nimmt einen Vorschlag teilweise an', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await seedProposal(page);

    await page.goto('/');
    const card = page.getByTestId('program-proposal-open');
    await expect(card).toContainText('Neuer Plan vorgeschlagen');
    await card.getByRole('link', { name: 'Ansehen' }).click();
    await expect(page).toHaveURL(/\/program\/proposal$/);

    await expect(
      page.getByRole('heading', { level: 2, name: 'Programm überarbeitet' }),
    ).toBeVisible();
    await expect(page.getByTestId('proposal-counts')).toContainText('1 ersetzt');
    await expect(page.getByTestId('proposal-counts')).toContainText('1 angepasst');
    const tabs = page.getByRole('tab');
    await expect(tabs).toHaveCount(3);
    await expect(tabs.first()).toHaveAttribute('aria-selected', 'true');

    const exchange = page.getByTestId('proposal-change');
    await expect(exchange).toHaveCount(1);
    await expect(exchange).toContainText('Abwechslung');
    if (info.project.name.startsWith('desktop')) {
      await expect(
        page.getByRole('complementary', { name: 'Erklärung des Trainers' }),
      ).toBeVisible();
    }

    // Tastatur: Leertaste behält den Austausch, Pfeil wechselt den Tag
    await exchange.focus();
    await page.keyboard.press('Space');
    await expect(exchange.getByTestId('proposal-keep')).toHaveAttribute('aria-pressed', 'true');
    await tabs.first().focus();
    await page.keyboard.press('End');
    await expect(tabs.last()).toHaveAttribute('aria-selected', 'true');
    await expect(page.getByTestId('proposal-change')).toContainText('Angepasst: erhöht');

    await page.getByRole('button', { name: '1 von 2 Änderungen annehmen' }).click();
    await expect(page.getByText('Teilweise angenommen.')).toBeVisible();
    await expect(page).toHaveURL(/\/program$/);

    await page.goto('/program/proposal');
    await expect(page.getByText('Kein offener Vorschlag')).toBeVisible();
  });

  test('lehnt einen Vorschlag mit Grund ab', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await seedProposal(page);

    await page.goto('/program/proposal');
    await expect(page.getByTestId('proposal-change')).toHaveCount(1);
    await page.getByRole('button', { name: 'Weitere Entscheidungen' }).click();
    await page.getByRole('menuitem', { name: 'Ablehnen' }).click();
    const sheet = page.getByRole('dialog', { name: 'Vorschlag ablehnen' });
    await sheet.getByRole('button', { name: 'Zu schwer' }).click();
    await sheet.getByRole('button', { name: 'Ablehnen' }).click();
    await expect(page.getByText('Abgelehnt. Dein Programm bleibt, wie es ist.')).toBeVisible();
    await expect(page).toHaveURL(/\/program$/);
  });
});
