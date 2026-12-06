import { expect, signedIn, test } from './fixtures';

// Eigenes Konto für An- und Abmelden: Die Abmeldung beendet die Keycloak-Sitzung, sportler1 bleibt für die
// übrigen Tests angemeldet (auth.setup.ts).
const USER = 'sportler2';

test.describe('Anmeldung und Abmeldung', () => {
  test('meldet über Keycloak an, hält keine Tokens im Browser und meldet überall ab', async ({
    page,
    context,
  }) => {
    await page.goto('/plans');
    await expect(page).toHaveURL(/\/welcome$/);

    await page.getByRole('button', { name: 'Anmelden' }).click();
    await page.locator('#username').fill(USER);
    await page.locator('#password').fill(USER);
    await page.locator('#kc-login').click();

    // Bei der ersten Anmeldung (frische Datenbank, z. B. in der CI) zuerst die Datenschutzhinweise (#45)
    const agree = page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ });
    await expect(page.getByTestId('home-status').or(agree)).toBeVisible();
    if (await agree.isVisible()) {
      await expect(page).toHaveURL(/\/consent/);
      await agree.check();
      await page.getByRole('button', { name: 'Bestätigen & fortfahren' }).click();
      // Die erste Bestätigung führt ins Erstgespräch (#112)
      await page.waitForURL((url) => url.pathname === '/onboarding');
      await page.goto('/');
    }

    // Dashboard nach der Anmeldung
    await expect(page).toHaveURL((url) => url.pathname === '/');
    await expect(page.getByTestId('home-status')).toBeVisible();

    // Für die App nur das Sitzungscookie (HttpOnly), das CSRF-Token, Gerätesprache und -zeitzone (ADR 0114, #280) und
    // je nach Stand der Erstbefüllung den Merker der lokalen Kopie, keine Tokens von Keycloak.
    // Die Cookies von Keycloak selbst gelten nur für dessen Pfad /realms/… (lokal derselbe Host).
    const appCookies = (await context.cookies(page.url())).filter(
      (c) => !c.path.startsWith('/realms'),
    );
    expect(
      appCookies
        .map((c) => c.name)
        .filter((name) => name !== 'gymprint-local')
        .sort(),
    ).toEqual(['SESSION', 'XSRF-TOKEN', 'gymprint-lang', 'gymprint-zone']);
    expect(appCookies.find((c) => c.name === 'SESSION')).toMatchObject({
      httpOnly: true,
      sameSite: 'Lax',
    });
    const storage = await page.evaluate(() =>
      JSON.stringify({ ...localStorage, ...sessionStorage }),
    );
    expect(storage).not.toMatch(/eyJ[\w-]+\.[\w-]+\./);

    await page.goto('/settings');
    await page.getByRole('main').getByRole('button', { name: 'Abmelden' }).click();
    await expect(page).toHaveURL(/\/welcome$/);

    // Gymprint-Sitzung beendet …
    await page.goto('/');
    await expect(page).toHaveURL(/\/welcome$/);
    // … und Keycloak-Sitzung auch: erneutes Anmelden fragt wieder nach dem Passwort
    await page.getByRole('button', { name: 'Anmelden' }).click();
    await expect(page.locator('#username')).toBeVisible();
  });
});

test.describe('Willkommensseite angemeldet', () => {
  test.use(signedIn);

  test('leitet ins Dashboard weiter', async ({ page }) => {
    await page.goto('/welcome');
    await expect(page).toHaveURL((url) => url.pathname === '/');
    await expect(page.getByTestId('home-status')).toBeVisible();
  });
});
