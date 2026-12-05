import {
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingStarten,
} from './abnahme';

/**
 * Abnahmekriterium 20: Plank als Halten auf Zeit mit Timer, Laufband als Ausdauer mit Dauer und Distanz; beide in der
 * Historie mit passenden Kennzahlen statt Gewicht und Wiederholungen.
 */
test('AK 20: Plank auf Zeit, Laufband als Ausdauer, Historie mit passenden Kennzahlen', async ({
  browser,
}, info) => {
  const { page } = await neuePerson(browser, info);
  await page.clock.install();
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Hohe Planke', 'Joggen auf dem Laufband']);
  await trainingStarten(page, plan);
  const aktiv = page.getByTestId('active-set');

  await page.getByTestId('timer-start').click();
  await page.clock.fastForward('00:20');
  await page.getByTestId('timer-stop').click();
  await expect(page.getByTestId('confirm-band')).toContainText(/Satz 1 · 2\d s/);
  nachweis(info, 'Plank mit Timer erfasst');

  await page.getByRole('button', { name: /Joggen auf dem Laufband.* von / }).click();
  await page.getByTestId('timer-start').click();
  await page.clock.fastForward('10:00');
  const distanz = aktiv.getByRole('spinbutton', { name: 'Distanz' });
  await distanz.fill('2000');
  await distanz.blur();
  await page.getByRole('button', { name: 'Satz beenden' }).click();
  await expect(page.getByTestId('confirm-band')).toContainText(/10:0\d · 2,0 km/);
  nachweis(info, 'Laufband mit Dauer und Distanz erfasst');

  await page.getByTestId('workout-end').click();
  await page
    .getByRole('dialog', { name: 'Training beenden?' })
    .getByRole('button', { name: 'Training speichern' })
    .click();
  await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
  const einheit = page.url().split('/').at(-1);

  await page.goto(`/history/${einheit}`);
  const uebungen = page.getByTestId('history-exercise');
  await expect(uebungen).toHaveCount(2, { timeout: 20_000 });
  await expect(uebungen.first().getByTestId('history-set')).toHaveText([/^\s*2\d s\s*$/]);
  await expect(uebungen.nth(1).getByTestId('history-set')).toHaveText([/^\s*10:0\d · 2,0 km\s*$/]);
  await expect(page.getByTestId('history-distance')).toContainText(/2,0 km/);
  await expect(uebungen.first()).not.toContainText(/kg|Wdh\./);
  await expect(uebungen.nth(1)).not.toContainText(/kg|Wdh\./);
  nachweis(info, 'Historie: Haltezeit und Dauer · Distanz, kein Gewicht und keine Wiederholungen');
});
