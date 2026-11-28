import { expect, test } from './fixtures';
import { person, synced } from './sessions';

/** Optional: Bildschirmfotos der fünf Screens zum Vergleich mit den Artboards (`RIVALS_SCREENSHOTS=<ordner>`). */
const SHOTS = process.env['RIVALS_SCREENSHOTS'];

/**
 * Kontrahenten-Modus (#115): standardmäßig aus, Einschalten nur nach drei Schritten, Einstellungen, Pausieren auf
 * einem Gerät wirkt nach dem Abgleich auf dem zweiten, Widerruf mit Folgen; ohne Einwilligung führt `/rivals` zum
 * Einschalten.
 */
test.describe('Kontrahenten-Modus (#115)', () => {
  test('schaltet nach drei Schritten ein, pausiert und widerruft', async ({ browser }, info) => {
    const { page, device } = await person(browser, info);
    const shot = async (name: string) => {
      if (SHOTS)
        await page.screenshot({
          path: `${SHOTS}/${name}-${info.project.name}.png`,
          fullPage: true,
        });
    };

    // Ohne Einwilligung: kein Eintrag in der Navigation, /rivals führt zum Einschalten
    await page.goto('/rivals');
    await expect(page).toHaveURL(/\/rivals\/consent$/);
    await expect(page.getByText('Kontrahenten-Modus · Schritt 1 von 3')).toBeVisible();

    await page.goto('/settings');
    await expect(page.getByTestId('settings-rivals')).toContainText('Aus');
    await page.getByTestId('settings-rivals').click();
    await expect(page).toHaveURL(/\/settings\/rivals$/);
    await page.getByRole('switch', { name: /Kontrahenten-Modus/ }).click();
    await expect(page).toHaveURL(/\/rivals\/consent$/);

    await expect(page.getByRole('heading', { name: 'Das erfahren sie nie' })).toBeVisible();
    await shot('KontrahentenEinwilligung');
    await page.getByTestId('rival-consent-next').click();
    await expect(page.getByTestId('rival-consent-notification')).toContainText(
      'hat ein Training gestartet',
    );
    await shot('KontrahentenEinwilligung2');
    await page.getByRole('switch', { name: /Wert bei Bestleistungen mitteilen/ }).uncheck();
    await page.getByTestId('rival-consent-next').click();
    await expect(page.getByTestId('rival-consent-reaction')).toContainText('Heute bist du vorn!');
    await expect(page.getByTestId('rival-consent-form')).toContainText('Form: neutral');
    await shot('KontrahentenEinwilligung3');
    await page.getByTestId('rival-consent-agree').click();
    await expect(page).toHaveURL(/\/settings\/rivals$/);
    await synced(page);

    await expect(page.getByRole('switch', { name: /Kontrahenten-Modus/ })).toBeChecked();
    await expect(page.getByRole('switch', { name: /Werte bei Bestleistungen/ })).not.toBeChecked();
    await page.getByRole('switch', { name: /Ruhezeiten/ }).check();
    await expect(page.getByTestId('rival-settings-quiet-from')).toHaveValue('22:00');
    await shot('EinstellungenKontrahenten');

    // Pausieren offline auf diesem Gerät, nach dem Abgleich auf dem zweiten
    const secondContext = await device();
    const second = await secondContext.newPage();
    await second.goto('/settings/rivals');
    await expect(second.getByRole('switch', { name: /Kontrahenten-Modus/ })).toBeChecked();
    await page.context().setOffline(true);
    await page.getByRole('switch', { name: /Kontrahenten-Modus/ }).uncheck();
    await expect(page.getByTestId('rival-settings-revoke')).toBeDisabled();
    await page.context().setOffline(false);
    await synced(page);
    await synced(second);
    await second.reload();
    await expect(second.getByRole('switch', { name: /Kontrahenten-Modus/ })).not.toBeChecked();
    // Pausiert bleibt die Übersicht erreichbar
    await second.goto('/rivals');
    await expect(second).toHaveURL(/\/rivals$/);
    await secondContext.close();

    // Widerruf nennt die Folgen; danach führt /rivals wieder zum Einschalten
    await page.getByTestId('rival-settings-revoke').click();
    const sheet = page.getByRole('dialog', { name: 'Einwilligung widerrufen?' });
    await expect(sheet).toContainText('auch bei deinen Kontrahenten');
    await shot('EinwilligungWiderrufen');
    await sheet.getByTestId('rival-revoke-confirm').click();
    await expect(page.getByTestId('rival-settings-off')).toBeVisible();
    await page.goto('/rivals');
    await expect(page).toHaveURL(/\/rivals\/consent$/);
    await page.context().close();
  });
});
