import { expect, test } from './fixtures';
import { person, synced } from './sessions';

/**
 * Ernährung (#93): Tagesansicht mit Einträgen nach Mahlzeit, Bearbeiten und Löschen mit Rückgängig, Wasser in Schritten
 * über das Ziel hinaus, Tagesziele über die Kopfzeile, frühere Tage, „Häufig“ und Wasser von zwei Geräten offline
 * (Abnahmekriterium: zweimal 250 ml ergeben 500 ml). Jede Person ist neu, weil die Projekte parallel laufen.
 */
test.describe('Ernährung (#93)', () => {
  test('trägt ein, bearbeitet, löscht mit Rückgängig und ändert die Tagesziele', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/nutrition');
    await expect(page.getByTestId('nutrition-day')).toContainText('Heute');
    await expect(page.getByTestId('nutrition-remaining')).toHaveText('2.500');
    await expect(page.getByTestId('nutrition-empty')).toBeVisible();

    // Neuer Eintrag
    await page.getByTestId('nutrition-add').click();
    let sheet = page.getByRole('dialog', { name: 'Eintrag hinzufügen' });
    await sheet.getByRole('button', { name: 'Mittag' }).click();
    await sheet.getByLabel('Was?').fill('Reis mit Huhn');
    await sheet.getByLabel('Kalorien (kcal)').fill('680');
    await sheet.getByLabel('Protein (g)').fill('45,5');
    await sheet.getByTestId('nutrition-entry-save').click();
    await expect(sheet).toBeHidden();
    const lunch = page.getByTestId('nutrition-meal-lunch');
    await expect(lunch).toContainText('Reis mit Huhn');
    await expect(page.getByTestId('nutrition-remaining')).toHaveText('1.820');

    // Bearbeiten
    await lunch.getByRole('button', { name: /^Reis mit Huhn, 680.kcal, bearbeiten$/ }).click();
    sheet = page.getByRole('dialog', { name: 'Eintrag bearbeiten' });
    await sheet.getByLabel('Kalorien (kcal)').fill('700');
    await sheet.getByTestId('nutrition-entry-save').click();
    await expect(page.getByTestId('nutrition-remaining')).toHaveText('1.800');

    // Löschen und zurücknehmen
    await lunch.getByRole('button', { name: /^Reis mit Huhn, 700.kcal, bearbeiten$/ }).click();
    await page.getByTestId('nutrition-entry-delete').click();
    await expect(page.getByTestId('nutrition-empty')).toBeVisible();
    await page.getByRole('button', { name: 'Rückgängig' }).click();
    await expect(page.getByTestId('nutrition-meal-lunch')).toContainText('Reis mit Huhn');

    // Tagesziele über die Kopfzeile
    await page.getByRole('button', { name: 'Tagesziele' }).click();
    sheet = page.getByRole('dialog', { name: 'Tagesziele' });
    await sheet.getByRole('spinbutton', { name: 'Kalorien' }).fill('2200');
    await sheet.getByTestId('nutrition-goals-save').click();
    await expect(sheet).toBeHidden();
    await expect(page.getByTestId('nutrition-remaining')).toHaveText('1.500');

    // Bleibt nach dem Abgleich und Neuladen
    await synced(page);
    await page.reload();
    await expect(page.getByTestId('nutrition-remaining')).toHaveText('1.500');

    // Gestern: leer, mit denselben (heute geänderten) Zielen erst ab heute
    await page.getByRole('button', { name: 'Vorheriger Tag' }).click();
    await expect(page.getByTestId('nutrition-day')).toContainText('Gestern');
    await expect(page).toHaveURL(/[?&]day=\d{4}-\d{2}-\d{2}/);
    await expect(page.getByTestId('nutrition-empty')).toBeVisible();
    await page.getByRole('button', { name: 'Nächster Tag' }).click();
    await expect(page.getByTestId('nutrition-day')).toContainText('Heute');
    await page.context().close();
  });

  test('zählt Wasser von zwei Geräten offline zusammen und nimmt den letzten Schritt zurück', async ({
    browser,
  }, info) => {
    const { page: first, device } = await person(browser, info);
    const secondContext = await device();
    const second = await secondContext.newPage();
    for (const page of [first, second]) {
      await page.goto('/nutrition');
      await expect(page.getByTestId('nutrition-water-amount')).toHaveText(/^0.ml$/);
      await synced(page);
    }

    // Beide Geräte offline, jedes trägt 250 ml ein
    for (const page of [first, second]) {
      await page.context().setOffline(true);
      await page.getByRole('button', { name: /^250.ml Wasser hinzufügen$/ }).click();
      await expect(page.getByTestId('nutrition-water-amount')).toHaveText(/^250.ml$/);
    }
    for (const page of [first, second]) {
      await page.context().setOffline(false);
      await synced(page);
    }
    for (const page of [first, second]) {
      await page.reload();
      await expect(page.getByTestId('nutrition-water-amount')).toHaveText(/^500.ml$/);
    }

    // Über das Ziel hinaus und zurück
    for (let i = 0; i < 3; i++)
      await first.getByRole('button', { name: /^1.000.ml Wasser hinzufügen$/ }).click();
    await expect(first.getByTestId('nutrition-water-amount')).toHaveText(/^3,5.l$/);
    await first.getByRole('button', { name: /^1.000.ml Wasser zurücknehmen$/ }).click();
    await expect(first.getByTestId('nutrition-water-amount')).toHaveText(/^2,5.l$/);
    await synced(first);
    await second.reload();
    await expect(second.getByTestId('nutrition-water-amount')).toHaveText(/^2,5.l$/);

    // „Häufig“: ein Favorit lässt sich mit einem Tippen erneut eintragen
    await first.getByTestId('nutrition-add').click();
    const sheet = first.getByRole('dialog', { name: 'Eintrag hinzufügen' });
    await sheet.getByLabel('Was?').fill('Skyr');
    await sheet.getByLabel('Kalorien (kcal)').fill('120');
    await sheet.getByTestId('nutrition-entry-save').click();
    await first.getByRole('button', { name: 'Skyr als Favorit' }).click();
    await first.getByRole('button', { name: /^Skyr, 120.kcal, erneut eintragen$/ }).click();
    await expect(first.getByTestId('nutrition-entry')).toHaveCount(2);
    await expect(first.getByTestId('nutrition-eaten')).toHaveText('240');

    await secondContext.close();
    await first.context().close();
  });
});
