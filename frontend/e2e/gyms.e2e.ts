import { type Page } from '@playwright/test';

import { expect, expectAccessible, localRecord, signedIn, syncedSeq, test } from './fixtures';

test.use(signedIn);

/** Gyms aus den Entwicklungsdaten (`dev-data-gyms`). */
const EHRENFELD = 'b7c1e0f0-0000-4000-8000-000000000001';

async function openSearch(page: Page): Promise<void> {
  await page.goto('/gyms');
  await expect(page.getByRole('heading', { level: 1, name: 'Gyms' })).toBeVisible();
  await expect.poll(() => syncedSeq(page)).not.toBeNull();
}

test.describe('Gyms', () => {
  test('findet Gyms über Name, Anbieter und Ort und zeigt die Gym-Seite', async ({ page }) => {
    await openSearch(page);
    await expectAccessible(page);

    const search = page.getByRole('searchbox', { name: 'Gym oder Ort' });
    await search.fill('kraftwerk koeln');
    const results = page.getByTestId('gym-results');
    await expect(results.getByRole('link', { name: 'Kraftwerk Köln Ehrenfeld' })).toBeVisible();
    await expect(results.getByRole('link', { name: 'Kraftwerk Köln Südstadt' })).toBeVisible();
    await expect(results).not.toContainText('Berlin Mitte');
    await expectAccessible(page);

    await results.getByRole('link', { name: 'Kraftwerk Köln Ehrenfeld' }).click();
    await expect(page).toHaveURL(new RegExp(`/gyms/${EHRENFELD}$`));
    const gym = page.getByTestId('gym-page');
    await expect(
      gym.getByRole('heading', { level: 2, name: 'Kraftwerk Köln Ehrenfeld' }),
    ).toBeVisible();
    await expect(gym).toContainText('Venloer Straße 300, 50823 Köln');
    await expect(gym).toContainText('zuletzt aktualisiert');
    await expect(gym.getByRole('button', { name: 'Anbieter hinterlegen' })).toBeVisible();
    await expectAccessible(page);
  });

  test('zeigt beim Anlegen ähnliche Gyms; „Das ist es“ öffnet das vorhandene', async ({ page }) => {
    await page.goto('/gyms/new');
    await expect(page.getByRole('heading', { level: 2, name: 'Wie heißt das Gym?' })).toBeVisible();
    await page.getByRole('textbox', { name: /^Name/ }).fill('Iron Temple');
    await page.getByRole('textbox', { name: /^Ort/ }).fill('Köln');
    const similar = page.getByTestId('gym-similar');
    await expect(similar).toContainText('Iron Temple Köln');
    await expect(page.getByRole('button', { name: 'Trotzdem neu anlegen' })).toBeVisible();
    await expectAccessible(page);

    await similar.getByRole('link', { name: 'Das ist es' }).first().click();
    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]+\?offer=1$/);
    await expect(page.getByText('Gefunden. Hinterlege es als festes Gym')).toBeVisible();
  });

  test('legt ein Gym an, merkt es als Favorit und findet es danach', async ({ page }, testInfo) => {
    // Alle Geräteprojekte teilen sich das Konto; Favoriten ändert nur ein Projekt
    test.skip(testInfo.project.name !== 'phone-chromium', 'nur ein Projekt je Konto');
    // Eindeutig in Name und Ort, sonst hält der Server es für eine Dublette früherer Läufe
    const token = Date.now().toString(36);
    const name = `E2E ${token} Studio`;

    await openSearch(page);
    await page.getByRole('searchbox', { name: 'Gym oder Ort' }).fill(name);
    await page.getByTestId('gym-add').click();
    await expect(page.getByRole('textbox', { name: /^Name/ })).toHaveValue(name);
    await page.getByRole('textbox', { name: /^Ort/ }).fill(`Ort ${token}`);
    await page.getByTestId('gym-next').click();

    await expect(
      page.getByRole('heading', { level: 2, name: 'Geräte', exact: true }),
    ).toBeVisible();
    await expect(page.getByTestId('gym-copy')).toBeVisible();
    await expectAccessible(page);
    await page.getByTestId('gym-done').click();
    await page.getByRole('dialog').getByRole('button', { name: 'Zu Favoriten' }).click();

    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}$/);
    const id = page.url().split('/').at(-1)!;
    await expect(page.getByTestId('gym-page')).toContainText(name);
    // Übertragen: die Seite zeigt keinen lokalen Zustand mehr, der Spiegel kennt die Version
    await expect(page.getByTestId('gym-local-state')).toHaveCount(0);
    await expect.poll(async () => (await localRecord(page, 'gym', id))?.['version']).toBe(0);
    await expect(page.getByTestId('gym-favorite')).toHaveAttribute('aria-pressed', 'true');

    // Unter „Mein Gym“ und in der Suche
    await page.goto('/settings/gym');
    await expect(page.getByTestId('my-gym-favorites')).toContainText(name);
    await expectAccessible(page);
    await page.getByRole('button', { name: `${name} aus den Favoriten entfernen` }).click();
    await expect(page.getByTestId('my-gym-favorites')).toHaveCount(0);

    await openSearch(page);
    await page.getByRole('searchbox', { name: 'Gym oder Ort' }).fill(name);
    await expect(page.getByTestId('gym-results').getByRole('link', { name })).toBeVisible();
  });
});
