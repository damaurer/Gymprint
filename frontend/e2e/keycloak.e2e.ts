import { expect, expectAccessible, test } from './fixtures';

/**
 * Keycloak-Theme „gymprint“ (#47, ADR 0022): Anmeldeseite und „Passwort vergessen“ im Gymprint-Stil, ohne
 * axe-Befund in hell und dunkel. Die Seiten liefert Keycloak aus; der Test geht über den Anmeldeknopf der App.
 */
test.describe('Keycloak im Gymprint-Design', () => {
  test('Anmeldeseite und Passwort vergessen im Gymprint-Stil, ohne axe-Befund', async ({
    page,
  }) => {
    await page.goto('/welcome');
    await page.getByRole('button', { name: 'Anmelden' }).click();
    await expect(page).toHaveURL(/\/realms\/gymprint\/protocol\/openid-connect\/auth/);

    await expect(page.getByRole('heading', { level: 1, name: 'Anmelden' })).toBeVisible();
    await expect(page.getByText('Gymprint ist nur auf Einladung nutzbar.')).toBeVisible();
    await expect(page.getByRole('checkbox', { name: 'Angemeldet bleiben' })).toBeVisible();

    // Stil und Schriften aus dem Theme, keine fremden Quellen
    const login = page.locator('#kc-login');
    expect(await login.evaluate((el) => getComputedStyle(el).fontFamily)).toContain(
      'Space Grotesk',
    );
    expect((await login.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(48);
    expect(
      await page.evaluate(() =>
        performance
          .getEntriesByType('resource')
          .map((entry) => new URL(entry.name).host)
          .filter((host) => host !== location.host),
      ),
    ).toEqual([]);
    await expectAccessible(page);

    await page.getByRole('link', { name: 'Passwort vergessen?' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Passwort vergessen' })).toBeVisible();
    await expectAccessible(page);
  });
});
