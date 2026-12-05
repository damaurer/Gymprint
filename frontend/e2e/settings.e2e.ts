import { type Locator, type Page } from '@playwright/test';

import { expect, secondDevice, signedIn, syncedSeq, test, waitForServiceWorker } from './fixtures';

test.use(signedIn);

/** Öffnet die Einstellungen und wartet, bis die Erstbefüllung durch ist und der Service Worker steuert. */
async function openSettings(page: Page): Promise<void> {
  await page.goto('/settings');
  await expect(page.getByRole('heading', { level: 2, name: 'App und Daten' })).toBeVisible();
  await expect.poll(() => syncedSeq(page)).not.toBeNull();
}

/** Wählt in einer Auswahlzeile eine Möglichkeit im Sheet. */
async function choose(page: Page, row: Locator, option: string): Promise<void> {
  await row.getByRole('button').click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('button', { name: option }).click();
  await expect(sheet).toBeHidden();
}

test.describe('Einstellungen', () => {
  test('zeigt die Gruppen des Artboards mit Statistik, Hilfe und Version', async ({ page }) => {
    await openSettings(page);
    for (const group of [
      'Erinnerungen',
      'KI-Trainer',
      'Training',
      'App und Daten',
      'Konto',
      'Hilfe und Rechtliches',
    ])
      await expect(page.getByRole('heading', { level: 2, name: group })).toBeVisible();
    const statistics = page.getByTestId('settings-statistics');
    for (const label of ['Einheiten', 'Pläne', 'Eigene Übungen'])
      await expect(statistics).toContainText(label);
    await expect(statistics).not.toContainText('–');
    await expect(page.getByTestId('settings-feedback')).toHaveAttribute('href', /\/issues$/);
    await expect(page.getByTestId('settings-version')).toBeVisible();
    // sportler1 ist kein Administrator
    await expect(page.getByRole('link', { name: 'Administration' })).toHaveCount(0);
    await page.getByTestId('settings-privacy').click();
    await expect(page).toHaveURL(/\/settings\/privacy$/);
  });

  test('zeigt den KI-Verbrauch des Monats, der letzten sechs Monate und nach Art (#254)', async ({
    page,
  }) => {
    await openSettings(page);
    await page.getByTestId('settings-usage').click();
    await expect(page).toHaveURL(/\/settings\/ai-usage$/);
    await expect(
      page.getByRole('heading', { level: 2, name: /^Laufender Monat · / }),
    ).toBeVisible();
    await expect(page.getByTestId('ai-usage-total')).toContainText('$');
    await expect(page.getByTestId('ai-usage-today')).toContainText('Anfragen an den Trainer');
    await expect(
      page.getByRole('heading', { level: 2, name: 'Aufteilung im Monat' }),
    ).toBeVisible();
    await expect(page.getByTestId('ai-usage-months').getByRole('listitem')).toHaveCount(6);
  });

  test('ohne Abrechnung kein Abschnitt; mit Abrechnung erst bestätigen, dann Zahlungsmittel hinterlegen (#255)', async ({
    page,
  }) => {
    await openSettings(page);
    await page.getByTestId('settings-usage').click();
    await expect(page.getByTestId('ai-usage-total')).toBeVisible();
    // Standard der Testumgebung: Abrechnung aus
    await expect(page.getByTestId('billing')).toHaveCount(0);

    await page.route('**/api/billing', (route) =>
      route.fulfill({
        json: {
          enabled: true,
          passThrough: true,
          status: 'none',
          termsVersion: 1,
          termsAccepted: false,
          lastPaidAt: null,
          lastPaidCents: null,
          openCents: 0,
          minimumCents: 500,
          currency: 'EUR',
        },
      }),
    );
    let checkout: unknown = null;
    await page.route('**/api/billing/checkout', (route) => {
      checkout = route.request().postDataJSON();
      return route.fulfill({ status: 503, json: { errorKey: 'error.billing.unavailable' } });
    });
    await page.reload();
    const billing = page.getByTestId('billing');
    await expect(billing.getByRole('heading', { level: 2, name: 'Abrechnung' })).toBeVisible();
    await billing.getByRole('button', { name: 'Zahlungsmittel hinterlegen' }).click();
    await expect(billing.getByRole('alert')).toContainText('Kostenumlage');
    await billing.getByRole('checkbox').check();
    await billing.getByRole('button', { name: 'Zahlungsmittel hinterlegen' }).click();
    await expect(billing.getByRole('alert')).toContainText('lässt sich gerade nicht öffnen');
    expect(checkout).toEqual({ termsVersion: 1 });
  });

  test('offline auf Gerät A geändert, erscheint nach Wiederverbindung auf Gerät B; Vibration bleibt je Gerät', async ({
    page,
    context,
    browser,
  }, testInfo) => {
    // Alle Geräteprojekte teilen sich das Konto sportler1; gleichzeitige Läufe würden sich die
    // Einstellungen gegenseitig ändern. Die Kette (IndexedDB, Warteschlange, Abgleich) läuft deshalb
    // in einem Projekt, das Aussehen prüft der Test oben auf allen Geräten.
    test.skip(testInfo.project.name !== 'desktop-chromium', 'nur ein Projekt je Konto');

    await openSettings(page);
    await waitForServiceWorker(page);
    const deviceB = await secondDevice(browser);
    const pageB = await deviceB.newPage();
    await openSettings(pageB);

    // Ausgangslage aus früheren Läufen: jeweils den anderen Wert wählen
    const unitA = page.getByTestId('settings-weight-unit');
    const target = (await unitA.textContent())?.includes('Pfund')
      ? { option: 'Kilogramm (kg)', example: '82,5 kg' }
      : { option: 'Pfund (lb)', example: '181,9 lb' };
    const undoB = pageB.getByRole('button', { name: /„Rückgängig“ anbieten/ });
    const undo = (await undoB.textContent())?.includes('20 Sekunden')
      ? '5 Sekunden'
      : '20 Sekunden';

    // Gerät A offline: Gewichtseinheit ändern und Vibration nur hier ausschalten
    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();
    await choose(page, unitA, target.option);
    await expect(page.getByTestId('settings-example')).toContainText(target.example);
    await page.getByRole('switch', { name: /Vibration/ }).uncheck();
    // Weitere Benachrichtigungen (#92): Schalter je Anlass, synchronisiert wie alle Einstellungen
    const coachAnswer = page.getByRole('switch', { name: /KI-Antwort fertig/ });
    const coachAnswerOn = !(await coachAnswer.isChecked());
    await coachAnswer.setChecked(coachAnswerOn);
    await expect(page.getByText(/Noch nicht übertragene Änderungen: [12]/).first()).toBeVisible();

    // Gerät B ändert gleichzeitig eine andere Einstellung
    await pageB.getByRole('button', { name: /„Rückgängig“ anbieten/ }).click();
    await pageB.getByRole('dialog').getByRole('button', { name: undo }).click();
    await expect(pageB.getByRole('dialog')).toBeHidden();
    await expect(pageB.getByText('Alle Änderungen sind übertragen.')).toBeVisible();

    // Wiederverbindung: A überträgt und holt die Änderung von B
    await context.setOffline(false);
    await expect(page.getByText('Alle Änderungen sind übertragen.')).toBeVisible();
    await expect(page.getByRole('button', { name: /„Rückgängig“ anbieten/ })).toContainText(undo);

    // B holt beim nächsten Öffnen die Änderung von A; keine der beiden ging verloren
    await pageB.reload();
    await expect(pageB.getByTestId('settings-example')).toContainText(target.example);
    await expect(pageB.getByRole('button', { name: /„Rückgängig“ anbieten/ })).toContainText(undo);
    await expect(pageB.getByRole('switch', { name: /Vibration/ })).toBeChecked();
    if (coachAnswerOn)
      await expect(pageB.getByRole('switch', { name: /KI-Antwort fertig/ })).toBeChecked();
    else await expect(pageB.getByRole('switch', { name: /KI-Antwort fertig/ })).not.toBeChecked();
    await expect(page.getByRole('switch', { name: /Vibration/ })).not.toBeChecked();
    await deviceB.close();
  });
});
