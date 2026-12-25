import {
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  pauseZuschieben,
  test,
  trainingStarten,
} from './abnahme';

/**
 * Abnahmekriterium 19: Im Training ändert die Person beim Rudergerät die Intervalle von 40/20 auf 30/30 und stellt an
 * der Beinpresse „Sitz 5“ ein; beim nächsten Training ist beides vorbelegt.
 */
test('AK 19: Intervalle und Sitzhöhe beim nächsten Training vorbelegt', async ({
  browser,
}, info) => {
  const { page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  const plan = `Abnahme ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(plan);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  const planUrl = page.url();
  await page.getByTestId('plan-add-exercise').click();
  const picker = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  for (const begriff of ['Beinpresse', 'Rudergerät-Intervalle']) {
    await picker.getByRole('searchbox', { name: 'Übungen suchen' }).fill(begriff);
    const erster = picker.getByTestId('picker-list').getByTestId('picker-row').first();
    await expect(erster).toContainText(begriff);
    await erster.click();
  }
  await picker.getByTestId('picker-done').click();
  // Rudergerät im Plan als Intervall 40/20
  await page.getByTestId('plan-exercise-list').getByRole('link').nth(1).click();
  await page.getByRole('button', { name: '40/20 × 10' }).click();
  await page.getByTestId('config-save').click();
  await expect(page).toHaveURL(planUrl);
  // Der Plan ist mit der Konfiguration gespeichert
  await expect(page.getByTestId('plan-exercise-list')).toContainText('10 Runden · 40 s');

  // Erstes Training: Sitz 5 und 30/30
  await trainingStarten(page, plan);
  const aktiv = page.getByTestId('active-set');
  const geraet = page.locator('[data-testid="equipment-settings"]:visible');
  await geraet.click();
  const sheet = page.getByRole('dialog', { name: 'Geräteeinstellungen' });
  await sheet.getByRole('button', { name: 'Sitz' }).click();
  await sheet.getByRole('textbox', { name: 'Wert' }).fill('5');
  await sheet.getByTestId('equipment-save').click();
  await expect(geraet).toContainText('Sitz 5');
  await page.getByTestId('complete-set').click();
  await expect(page.getByTestId('rest-countdown')).toBeVisible();
  await pauseZuschieben(page);
  await page.getByRole('button', { name: /Rudergerät-Intervalle.* von / }).click();
  await expect(aktiv.getByTestId('interval-plan')).toHaveText(/Arbeit 0:40 · Pause 0:20/);
  for (const name of ['Arbeitszeit', 'Pausenzeit']) {
    const feld = aktiv.getByRole('spinbutton', { name });
    await feld.fill('0:30');
    await feld.blur();
  }
  await expect(aktiv.getByTestId('interval-plan')).toHaveText(/Arbeit 0:30 · Pause 0:30/);
  nachweis(info, 'Im Training: Beinpresse „Sitz 5“, Rudergerät von 40/20 auf 30/30');
  await page.getByTestId('workout-end').click();
  await page
    .getByRole('dialog', { name: 'Training beenden?' })
    .getByRole('button', { name: 'Training speichern' })
    .click();
  await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
  // Den Plan nicht ändern: die Einstellungen gelten trotzdem beim nächsten Mal
  const planFrage = page.getByTestId('plan-proposal');
  if (await planFrage.isVisible().catch(() => false))
    await page.getByTestId('plan-proposal-no').click();

  // Nächstes Training
  await trainingStarten(page, plan);
  await expect(geraet).toContainText('Sitz 5');
  await page.getByRole('button', { name: /Rudergerät-Intervalle.* von / }).click();
  await expect(aktiv.getByTestId('interval-plan')).toHaveText(/Arbeit 0:30 · Pause 0:30/);
  nachweis(info, 'Nächstes Training: „Sitz 5“ angezeigt, 30/30 vorbelegt, ohne erneute Eingabe');
});
