import {
  api,
  beispielprogramm,
  expect,
  nachweis,
  neuePerson,
  nurMitAnbieter,
  test,
  vorschlagOeffnen,
} from './abnahme';

/**
 * Abnahmekriterium 25: Nach zehn manuell angeforderten Aktualisierungen an einem Tag ist die Schaltfläche bis
 * Mitternacht gesperrt und nennt den Grund. Jede Anforderung erstellt einen Vorschlag beim Anbieter (fehlgeschlagene
 * zählen nicht); deshalb nur in `abnahme-ki`, mit Aufzeichnung `ProgramAutomationIT` (AK 25).
 */
test('AK 25: nach zehn Aktualisierungen bis Mitternacht gesperrt @ki', async ({
  browser,
  kiModus,
}, info) => {
  nurMitAnbieter(kiModus, info, ['ProgramAutomationIT (AK 25)']);
  test.setTimeout(3_600_000);
  const { page } = await neuePerson(browser, info);
  await beispielprogramm(page, [1, 3, 5]);
  for (let i = 1; i <= 10; i++) {
    const start = await api(page, 'POST', '/api/program/proposals', { source: 'manual' });
    expect(start.status).toBe(202);
    await vorschlagOeffnen(page);
    await page.getByTestId('proposal-reject').click();
    await page
      .getByRole('dialog')
      .getByRole('button', { name: /Ablehnen/ })
      .last()
      .click();
  }
  nachweis(info, 'Zehn Aktualisierungen angefordert');
  await page.goto('/program');
  const knopf = page.getByRole('button', { name: /Jetzt aktualisieren/ });
  await expect(knopf).toBeDisabled();
  await expect(page.getByText(/bis Mitternacht|morgen wieder/i)).toBeVisible();
  nachweis(info, 'Schaltfläche gesperrt, Grund genannt');
});
