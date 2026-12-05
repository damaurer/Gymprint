import { type Page } from '@playwright/test';

import { expect, signedIn, test, waitForServiceWorker } from './fixtures';

test.use(signedIn);

/** Zählt Abrufe von Version und Gesamtabzug (Netzwerkprotokoll, #55). */
function countLibraryRequests(page: Page) {
  const counts = { version: 0, library: 0 };
  page.on('request', (request) => {
    const { pathname } = new URL(request.url());
    if (pathname === '/api/exercises/library-version') counts.version++;
    if (pathname === '/api/exercises/library') counts.library++;
  });
  return counts;
}

/** Öffnet die Bibliothek und wartet, bis der Spiegel gefüllt ist. */
async function openLibrary(page: Page): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
}

async function search(page: Page, query: string): Promise<void> {
  await page.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
}

test.describe('Übungsbibliothek', () => {
  test('spiegelt die Bibliothek nur bei neuer Version und sucht offline', async ({
    page,
    context,
  }) => {
    const counts = countLibraryRequests(page);
    await openLibrary(page);
    expect(counts.library).toBe(1);

    // Neu laden: Version wird geprüft, der Gesamtabzug nicht erneut geladen
    const versionChecks = counts.version;
    await page.reload();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/);
    await expect.poll(() => counts.version).toBeGreaterThan(versionChecks);
    expect(counts.library).toBe(1);

    await waitForServiceWorker(page);
    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();

    const list = page.getByTestId('exercise-list');
    for (const query of ['Kniebeuge', 'kniebeuge']) {
      await search(page, query);
      await expect(list.getByRole('link').first()).toContainText('Kniebeuge');
    }
    // Englisch: Kniebeuge unter den ersten Treffern (vorn stehen Übungen, deren Name mit „Squat“ beginnt)
    await search(page, 'squat');
    await expect(list.getByRole('link', { name: /^Kniebeuge/ }).first()).toBeVisible();
    await search(page, 'bankdrucken');
    await expect(list.getByRole('link').first()).toContainText('Bankdrücken');

    // Detail auch offline: Smartphone als Sheet, ab Tablet rechts daneben mit eigener Adresse
    await list.getByRole('link').first().click();
    const detail = page.getByTestId('exercise-detail');
    await expect(detail.getByRole('heading', { level: 2 })).toContainText('Bankdrücken');
    await expect(detail).toContainText('Hauptmuskel');
    await expect(detail).toContainText('Herkunft und Prüfung');
    const isPhone = (page.viewportSize()?.width ?? 0) < 900;
    if (isPhone) {
      await expect(page.getByRole('dialog')).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toBeHidden();
      await expect(page).toHaveURL(/\/exercises$/);
    } else {
      await expect(page).toHaveURL(/\/exercises\/[0-9a-f-]{36}$/);
      await expect(page.getByTestId('exercise-list')).toBeVisible();
    }
    await context.setOffline(false);
  });

  test('zeigt bei keinem Treffer den leeren Zustand und filtert über Chips', async ({ page }) => {
    await openLibrary(page);
    await search(page, 'Landmine Meadows');
    await expect(page.getByTestId('exercise-empty')).toContainText(
      'Keine Übung gefunden für „Landmine Meadows“.',
    );
    await page.getByRole('button', { name: 'Suche und Filter zurücksetzen' }).click();

    await page.getByRole('button', { name: 'Rücken', exact: true }).click();
    await page.getByTestId('exercise-filters').click();
    const sheet = page.getByRole('dialog', { name: 'Filter' });
    await sheet.getByRole('button', { name: 'Kabelzug' }).click();
    await sheet.getByRole('button', { name: 'Fertig' }).click();
    await expect(sheet).toBeHidden();
    await expect(page.getByRole('button', { name: 'Filter „Kabelzug“ entfernen' })).toBeVisible();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d+ Übungen/);
    await expect(page.getByTestId('exercise-list').getByRole('link').first()).toBeVisible();
  });

  test('öffnet das Detail über einen direkten Link', async ({ page }) => {
    await openLibrary(page);
    const first = page.getByTestId('exercise-list').getByRole('link').first();
    const href = await first.getAttribute('href');
    await page.goto(href!);
    await expect(
      page.getByTestId('exercise-detail').getByRole('heading', { level: 2 }),
    ).toBeVisible();
    await expect(page.getByRole('link', { name: 'Zurück' })).toHaveAttribute('href', '/exercises');
  });

  test('„Über Gymprint“ nennt Quellen und Lizenzen', async ({ page }) => {
    await page.goto('/settings');
    await page.getByTestId('settings-about').click();
    await expect(page).toHaveURL(/\/settings\/about$/);
    const sources = page.getByTestId('about-sources');
    for (const name of ['free-exercise-db', 'wger Workout Manager', 'LOCALlift (eigener Bestand)'])
      await expect(sources.getByRole('heading', { name })).toBeVisible();
    await expect(sources.getByRole('link', { name: 'Lizenztext CC-BY-SA 4.0' })).toBeVisible();
    await expect(page.getByText(/Inter von Rasmus Andersson/)).toBeVisible();
    await expect(page.getByText(/eigene Gestaltung für Gymprint/)).toBeVisible();
  });
});
