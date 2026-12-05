import { expect, nachweis, neuePerson, nurMitAnbieter, test } from './abnahme';

const SATZ =
  'Ich will Muskeln aufbauen, kann dreimal die Woche eine Stunde und habe Probleme mit der linken Schulter';

/**
 * Abnahmekriterium 16: Im Erstgespräch beschreibt die Person ihr Ziel per Sprache. Der Agent fragt nicht erneut nach
 * Tagen oder Dauer, holt die Einwilligung für die Schulter ein, fragt nach der Erfahrung, zeigt eine Zusammenfassung
 * und speichert nach Bestätigung alles; danach in den Einstellungen sichtbar und änderbar. Die Spracheingabe bis ins
 * Eingabefeld prüft `voice-dictation.e2e.ts` mit dem echten Sprachmodell; auf realen Geräten das manuelle Protokoll.
 * Hier geht der erkannte Satz als Text ein.
 */
test('AK 16: Erstgespräch mit Schulterangabe und Einwilligung @ki', async ({
  browser,
  kiModus,
}, info) => {
  nurMitAnbieter(kiModus, info, [
    'OnboardingIT (AK 16)',
    'onboarding.e2e.ts',
    'voice-dictation.e2e.ts',
  ]);
  const { page } = await neuePerson(browser, info);
  await page.goto('/onboarding');
  const verlauf = page.getByTestId('onboarding-messages');
  await expect(verlauf).toBeVisible();
  const eingabe = page.getByTestId('onboarding-input');
  await eingabe.fill(SATZ);
  await eingabe.press('Enter');

  // Einwilligung für die Schulterangabe
  const einwilligung = page.getByTestId('onboarding-consent');
  await expect(einwilligung).toBeVisible({ timeout: 120_000 });
  await einwilligung.getByRole('button', { name: 'Ja, verwenden' }).click();
  nachweis(info, 'Einwilligung für die Schulterangabe eingeholt');

  // Nächste Frage: Erfahrung, nicht Tage oder Dauer
  const vorschlaege = page.getByRole('list', { name: 'Antwortvorschläge' });
  await expect(vorschlaege).toBeVisible({ timeout: 120_000 });
  const frage = (await verlauf.innerText()).split(SATZ).at(-1) ?? '';
  expect(frage).not.toMatch(/wie oft|wie viele Tage|wie lange.*(Einheit|Training)|Minuten/i);
  await expect(vorschlaege.getByRole('button', { name: 'Fortgeschritten' })).toBeVisible();
  nachweis(info, 'Keine erneute Frage nach Tagen oder Dauer, Frage nach der Erfahrung');
  await vorschlaege.getByRole('button', { name: 'Fortgeschritten' }).click();

  // Zusammenfassung, bestätigen
  const zusammenfassung = page.getByTestId('onboarding-summary');
  await expect(zusammenfassung).toBeVisible({ timeout: 120_000 });
  await expect(zusammenfassung).toContainText(/Muskelaufbau/);
  await expect(zusammenfassung).toContainText(/3/);
  await expect(zusammenfassung).toContainText(/60|1 Std/);
  await expect(zusammenfassung).toContainText(/Schulter/);
  await page.getByTestId('onboarding-confirm').click();
  await expect(page.getByTestId('onboarding-result')).toBeVisible();
  nachweis(info, 'Zusammenfassung gezeigt und bestätigt');

  // In den Einstellungen (Fitnessprofil) sichtbar und änderbar
  await page.goto('/profile');
  await expect(page.getByTestId('profile-section-experience')).toContainText('Fortgeschritten');
  await expect(page.locator('body')).toContainText(/Schulter/);
  await page.getByRole('button', { name: 'Erfahrung bearbeiten' }).click();
  const sheet = page.getByRole('dialog', { name: 'Erfahrung' });
  await sheet.getByRole('button', { name: 'Einsteiger' }).click();
  await sheet.getByTestId('profile-sheet-save').click();
  await expect(page.getByTestId('profile-section-experience')).toContainText('Einsteiger');
  nachweis(info, 'Angaben im Fitnessprofil sichtbar und änderbar');
});
