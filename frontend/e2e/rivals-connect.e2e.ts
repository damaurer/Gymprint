import { type Page, type TestInfo } from '@playwright/test';

import { expect, expectAccessible, test } from './fixtures';
import { person } from './sessions';

/** Optional: Bildschirmfotos der neun Screens zum Vergleich mit den Artboards (`RIVALS_SCREENSHOTS=<ordner>`). */
const SHOTS = process.env['RIVALS_SCREENSHOTS'];

async function shot(page: Page, info: TestInfo, name: string): Promise<void> {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${info.project.name}.png` });
}

/** Einschalten in drei Schritten; mit `?next=connect` geht es danach gleich zum Verbinden. */
async function consent(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/rivals\/consent\?next=connect$/);
  await page.getByTestId('rival-consent-next').click();
  await page.getByTestId('rival-consent-next').click();
  await expect(page.getByTestId('rival-consent-reaction')).toBeVisible();
  await page.getByTestId('rival-consent-agree').click();
  await expect(page).toHaveURL(/\/rivals\/connect$/);
}

/** Zahlencode, wie ihn die zeigende Person sieht. */
async function shownCode(page: Page): Promise<string> {
  const code = page.getByTestId('rival-code-number');
  await expect(code).toHaveText(/^\d{3} \d{3}$/);
  return ((await code.textContent()) ?? '').replace(/\D/g, '');
}

async function typeCode(page: Page, code: string): Promise<void> {
  for (const digit of code) await page.getByTestId(`rival-key-${digit}`).click();
}

async function enterCodeView(page: Page): Promise<void> {
  await page.getByRole('radio', { name: /Code scannen/ }).click();
  await page.getByTestId('rival-scan-enter-code').click();
  await expect(page.getByRole('heading', { name: 'Zahlencode' })).toBeVisible();
}

/**
 * Verbinden (#117): zwei Personen in eigenen Browser-Kontexten, A zeigt, B gibt den Zahlencode ein, beide bestätigen.
 * Dazu: ohne Einwilligung erst einschalten (auch über den Link aus der Kamera-App, dessen Token sofort aus der Adresse
 * verschwindet), Ausblenden bei `visibilitychange`, Abbruch auf einer Seite zeigt der anderen „Nicht verbunden“,
 * abgelaufene Codes zeigen „Code abgelaufen“.
 */
test.describe('Kontrahenten verbinden (#117)', () => {
  test('verbindet zwei Personen per Zahlencode, nachdem beide bestätigt haben', async ({
    browser,
  }, info) => {
    test.slow();
    const alex = (await person(browser, info)).page;
    const sam = (await person(browser, info)).page;
    const third = (await person(browser, info)).page;

    // Ohne Einwilligung kein Code und kein Scanner; der Link verliert sein Token sofort
    await sam.goto('/rivals/connect#q7Vf3kL0xYw2bN8sRt5uZA');
    await expect(sam).toHaveURL(/\/rivals\/consent\?next=connect$/);
    // Auch nicht im Verlauf: Zurück führt nicht auf die Adresse mit dem Token
    await sam.goBack();
    expect(sam.url()).not.toContain('q7Vf3kL0xYw2bN8sRt5uZA');
    await sam.goto('/rivals/connect');
    await consent(sam);
    expect(new URL(sam.url()).hash).toBe('');
    await expect(sam.getByRole('dialog')).toHaveCount(0);

    await alex.goto('/rivals/connect');
    await consent(alex);
    await expect(alex.getByRole('img', { name: 'QR-Code zum Verbinden' })).toBeVisible();
    await expect(
      alex.getByText(/QR-Code wechselt alle 10 Sekunden · Zahlencode gültig noch/),
    ).toBeVisible();
    await shot(alex, info, 'Verbinden');
    await expectAccessible(alex);

    // App im Hintergrund: Code weg, Antippen zeigt ihn wieder
    await alex.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' });
      document.dispatchEvent(new Event('visibilitychange'));
      Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
    });
    await expect(alex.getByTestId('rival-code-veil')).toContainText('Code ausgeblendet');
    await expect(alex.getByRole('img', { name: 'QR-Code zum Verbinden' })).toHaveCount(0);
    await alex.getByTestId('rival-code-veil').click();
    await expect(alex.getByRole('img', { name: 'QR-Code zum Verbinden' })).toBeVisible();

    // Abgelaufener Code: Fehler im Sheet mit Handlung
    await enterCodeView(sam);
    await shot(sam, info, 'Zahlencode');
    await typeCode(sam, '000000');
    const samSheet = sam.getByRole('dialog', { name: 'Verbinden' });
    await expect(samSheet.getByRole('alert')).toContainText('Code abgelaufen');
    await shot(sam, info, 'VerbindenFehler');
    await samSheet.getByRole('button', { name: 'Neu eingeben' }).click();
    await expect(sam.getByRole('group', { name: /0 von 6 Ziffern/ })).toBeVisible();

    // Eine dritte Person gibt den Code ein und bricht ab: bei Alex „Nicht verbunden“
    await third.goto('/rivals/connect');
    await consent(third);
    await enterCodeView(third);
    await typeCode(third, await shownCode(alex));
    const alexSheet = alex.getByRole('dialog', { name: 'Verbinden' });
    await expect(alexSheet.getByTestId('rival-pairing-name')).toBeVisible();
    await third.getByRole('dialog').getByRole('button', { name: 'Abbrechen' }).click();
    await expect(alexSheet.getByRole('alert')).toContainText('Nicht verbunden');
    await alexSheet.getByRole('button', { name: 'Noch einmal versuchen' }).click();
    await expect(alex.getByRole('img', { name: 'QR-Code zum Verbinden' })).toBeVisible();

    // Sam gibt Alex’ Code ein, beide sehen den Namen der anderen Person
    const code = await shownCode(alex);
    await typeCode(sam, code);
    await expect(samSheet.getByTestId('rival-pairing-name')).not.toHaveText(/Lädt/);
    await expect(alexSheet).toContainText('Mit dir verbinden möchte');
    await expect(alex.getByRole('img', { name: 'QR-Code zum Verbinden' })).toHaveCount(0);
    await shot(alex, info, 'VerbindenBestaetigen');
    await expectAccessible(alex);

    await samSheet.getByRole('button', { name: 'Verbinden' }).click();
    await expect(samSheet.getByTestId('rival-pairing-waiting')).toContainText(
      /Warte auf .* noch 1:/,
    );
    await shot(sam, info, 'VerbindenWarten');

    await alexSheet.getByRole('button', { name: 'Verbinden' }).click();
    await expect(alexSheet.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
    await expect(samSheet.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
    await shot(alex, info, 'VerbindenErfolg');
    await expect(alex).toHaveURL(/\/settings\/rivals$/);
    await expect(sam).toHaveURL(/\/settings\/rivals$/);

    // Schon verbunden: ein zweiter Versuch sagt es
    await alex.goto('/rivals/connect');
    await sam.goto('/rivals/connect');
    await enterCodeView(sam);
    await typeCode(sam, await shownCode(alex));
    await expect(samSheet.getByRole('alert')).toContainText('Ihr seid schon verbunden');

    await Promise.all([alex, sam, third].map((page) => page.context().close()));
  });

  test('startet die Kamera erst nach „Kamera öffnen“', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/rivals/connect');
    await consent(page);
    await page.evaluate(() => {
      const calls: unknown[] = [];
      (window as unknown as { cameraCalls: unknown[] }).cameraCalls = calls;
      Object.defineProperty(navigator, 'mediaDevices', {
        configurable: true,
        value: {
          getUserMedia: (constraints: unknown) => {
            calls.push(constraints);
            return Promise.reject(Object.assign(new Error('denied'), { name: 'NotAllowedError' }));
          },
        },
      });
    });
    await page.getByRole('radio', { name: /Code scannen/ }).click();
    await expect(
      page.getByRole('heading', { name: 'Code deines Gegenübers scannen' }),
    ).toBeVisible();
    await shot(page, info, 'ScannenStart');
    await expectAccessible(page);
    expect(
      await page.evaluate(() => (window as unknown as { cameraCalls: unknown[] }).cameraCalls),
    ).toHaveLength(0);
    await page.getByRole('button', { name: 'Kamera öffnen' }).click();
    await expect(page.getByTestId('rival-scan-problem')).toContainText('Zahlencode');
    expect(
      await page.evaluate(() => (window as unknown as { cameraCalls: unknown[] }).cameraCalls),
    ).toHaveLength(1);
    await page.context().close();
  });
});

test.describe('Kontrahenten verbinden mit vorgespielten Antworten (#117)', () => {
  test('pausiert die Anzeige, wenn sie auf dem Server beendet ist', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/rivals/connect');
    await consent(page);
    await expect(page.getByRole('img', { name: 'QR-Code zum Verbinden' })).toBeVisible();
    await page.context().route('**/api/rivals/pairing/displays/*/token', (route) =>
      route.fulfill({
        status: 409,
        contentType: 'application/problem+json',
        body: JSON.stringify({ type: '/problems/rival-pairing-display-ended', status: 409 }),
      }),
    );
    await expect(page.getByTestId('rival-code-veil')).toContainText('Anzeige pausiert', {
      timeout: 15_000,
    });
    await expect(page.getByText('5 Minuten ohne Scan · Code ausgeblendet')).toBeVisible();
    await shot(page, info, 'VerbindenPausiert');
    await page.context().unroute('**/api/rivals/pairing/displays/*/token');
    await page.getByTestId('rival-code-veil').click();
    await expect(page.getByRole('img', { name: 'QR-Code zum Verbinden' })).toBeVisible();
    await page.context().close();
  });
});
