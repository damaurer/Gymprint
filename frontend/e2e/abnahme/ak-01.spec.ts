import {
  alleSaetzeErfassen,
  bibliothekLaden,
  expect,
  geraet,
  letzteMail,
  linkAus,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingBeenden,
  trainingStarten,
} from './abnahme';

/**
 * Abnahmekriterium 1: Eine eingeladene Person registriert sich über den Einladungslink (ohne Einladung keine
 * Registrierung), bestätigt die Datenschutzhinweise, legt einen Plan mit drei Übungen an, absolviert ein Training und
 * sieht es in der Historie. Voraussetzung: Mitglieder dürfen einladen (Kontingent ≥ 1, lokal
 * `GYMPRINT_INVITATION_MEMBER_QUOTA`, auf staging in der Administration).
 */
test('AK 1: Einladung, Registrierung, Einwilligung, Plan, Training, Historie', async ({
  browser,
  page: ohneKonto,
}, info) => {
  // Ohne Einladung: Keycloak bietet keine Registrierung an
  await ohneKonto.goto('/oauth2/authorization/keycloak');
  await expect(ohneKonto.locator('#username')).toBeVisible();
  await expect(ohneKonto.getByRole('link', { name: /Registrieren|Register/i })).toHaveCount(0);
  nachweis(info, 'Anmeldeseite ohne Registrierungslink');

  // Ein Mitglied lädt per E-Mail ein
  const { page: mitglied } = await neuePerson(browser, info);
  const email = `abnahme-${Date.now().toString(36)}@example.org`;
  await mitglied.goto('/settings');
  await mitglied.getByRole('button', { name: 'Person einladen' }).click();
  const sheet = mitglied.getByRole('dialog', { name: 'Person einladen' });
  await sheet.getByRole('textbox', { name: 'E-Mail-Adresse' }).fill(email);
  await sheet.getByRole('button', { name: 'Einladung senden' }).click();
  await expect(mitglied.getByText('Einladung gesendet.')).toBeVisible();
  nachweis(info, 'Einladung über Einstellungen gesendet');

  // Die eingeladene Person öffnet den Link und legt ihr Passwort fest
  const mail = await letzteMail(email);
  const link = linkAus(mail, 'action-token');
  const context = await browser.newContext({
    ...geraet(info),
    storageState: { cookies: [], origins: [] },
  });
  const page = await context.newPage();
  await page.goto(link);
  await expect(page.getByText(/Passwort aktualisieren, E-Mail-Adresse verifizieren/)).toBeVisible();
  await page.getByRole('link', { name: 'Weiter' }).click();
  const passwort = 'Eingeladen-2026!';
  await page.locator('#password-new').fill(passwort);
  await page.locator('#password-confirm').fill(passwort);
  await page.locator('#kc-submit').click();
  nachweis(info, 'Passwort über den Einladungslink festgelegt, E-Mail-Adresse damit bestätigt');
  // Profil im Anmeldedienst: E-Mail steht schon, Name ergänzen
  await expect(page.locator('#email')).toHaveValue(email);
  await page.locator('#firstName').fill('Ina');
  await page.locator('#lastName').fill('Eingeladen');
  await page.locator('[type=submit]').click();
  await expect(page.getByText('Dein Konto ist eingerichtet.')).toBeVisible();
  await page.getByRole('link', { name: 'Zurück zu Gymprint' }).click();

  // Danach in die App: Datenschutzhinweise bestätigen
  await page.goto('/oauth2/authorization/keycloak');
  if (
    await page
      .locator('#username')
      .isVisible()
      .catch(() => false)
  ) {
    await page.locator('#username').fill(email);
    await page.locator('#password').fill(passwort);
    await page.locator('#kc-login').click();
  }
  await page.waitForURL((url) => url.pathname === '/consent');
  await page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ }).check();
  await page.getByRole('button', { name: /Bestätigen & fortfahren/ }).click();
  await page.waitForURL((url) => url.pathname === '/onboarding');
  nachweis(info, 'Datenschutzhinweise bestätigt');

  // Plan mit drei Übungen, Training, Historie
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Kniebeuge', 'Bankdrücken', 'Rudern']);
  nachweis(info, `Plan „${plan}“ mit drei Übungen angelegt`);
  await trainingStarten(page, plan);
  const saetze = await alleSaetzeErfassen(page);
  const einheit = await trainingBeenden(page);
  nachweis(info, `Training mit ${saetze} Sätzen abgeschlossen`);

  await page.goto('/history');
  const eintrag = page.getByTestId('history-entry');
  await expect(eintrag).toHaveCount(1, { timeout: 20_000 });
  await expect(eintrag.first()).toContainText(plan);
  await eintrag.first().getByRole('link').click();
  await expect(page).toHaveURL(new RegExp(`/history/${einheit}$`));
  await expect(page.getByTestId('history-exercise')).toHaveCount(3);
  nachweis(info, 'Einheit mit drei Übungen in der Historie');

  // Die Einladung gilt danach als angenommen
  await mitglied.reload();
  await expect(mitglied.getByText('Angenommen')).toBeVisible();
  await context.close();
});
