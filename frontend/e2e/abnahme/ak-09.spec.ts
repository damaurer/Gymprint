import {
  abgeglichen,
  beispielprogramm,
  expect,
  geraetErfassen,
  gymAnlegen,
  nachweis,
  neuePerson,
  test,
} from './abnahme';

/**
 * Abnahmekriterium 9: Zwei Personen melden die Beinpresse als defekt; ein betroffener Sportler erhält einen Vorschlag,
 * der sie ersetzt und mit „Gerät nicht verfügbar“ begründet; bis zur Annahme bleibt das bisherige Programm aktiv.
 * Dieser Ablauf prüft die Meldungen bis zur Wirksamkeit für alle und dass das Programm unverändert aktiv bleibt; den
 * Nachtlauf mit Vorschlag prüft `ProgramAutomationIT` (AK 9) mit `ReplayChatModel`.
 */
test('AK 9: Beinpresse zweimal defekt gemeldet, Programm bleibt aktiv', async ({
  browser,
}, info) => {
  const token = Date.now().toString(36);
  const geraet = `Beinpresse ${token}`;
  const a = await neuePerson(browser, info);
  const gymId = await gymAnlegen(a.page, `Presshalle ${token}`, `Köln ${token}`);
  await geraetErfassen(a.page, geraet, /Maschine/, /Beinpresse/);
  const programm = await beispielprogramm(a.page, [1, 3, 5]);
  await abgeglichen(a.page);

  const melden = async (page: typeof a.page) => {
    await page.goto(`/gyms/${gymId}`);
    await page.getByRole('button', { name: `Aktionen für ${geraet}` }).click();
    await page.getByRole('menuitem', { name: 'Defekt' }).click();
    await expect(page.getByText(`${geraet} als defekt gemeldet.`, { exact: false })).toBeVisible();
    await abgeglichen(page);
  };
  const b = await neuePerson(browser, info);
  const c = await neuePerson(browser, info);
  await melden(b.page);
  // Nach einer Meldung gilt es nur für B, für C noch nicht
  await c.page.goto(`/gyms/${gymId}`);
  await expect(c.page.getByTestId('gym-page')).toContainText(geraet);
  await melden(c.page);
  nachweis(info, 'Zwei Personen haben die Beinpresse als defekt gemeldet');

  await a.page.goto(`/gyms/${gymId}`);
  await expect(a.page.getByTestId('gym-page')).toContainText('Defekt', { timeout: 30_000 });
  nachweis(info, 'Nach der zweiten Meldung für alle defekt (auch für A)');

  await a.page.goto('/program');
  await expect(a.page.getByTestId('program-name')).toHaveText('Push Pull Beine');
  await expect(a.page.getByText(programm.days[2]!.label).first()).toBeVisible();
  nachweis(
    info,
    'Bisheriges Programm bleibt aktiv; der Vorschlag entsteht im Nachtlauf (ProgramAutomationIT)',
  );
});
