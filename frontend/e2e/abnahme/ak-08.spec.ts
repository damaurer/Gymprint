import {
  abgeglichen,
  expect,
  geraetErfassen,
  gymAnlegen,
  nachweis,
  neuePerson,
  nurMitAnbieter,
  test,
  vorschlagAnfordern,
} from './abnahme';

/**
 * Abnahmekriterium 8: Gym ohne Langhantel mit Kabelzug, Kurzhanteln bis 30 kg und Beinpresse; „Muskelaufbau, 3 Tage,
 * 60 Minuten, Fortgeschritten“ ergibt ein Programm nur mit dort ausführbaren Übungen, gerundeten Zielgewichten und
 * einer Gesamterklärung.
 */
test('AK 8: Programm für ein Gym ohne Langhantel @ki', async ({ browser, kiModus }, info) => {
  nurMitAnbieter(kiModus, info, ['ProgramProposalIT (AK 8)']);
  test.slow();
  const { page } = await neuePerson(browser, info);
  const token = Date.now().toString(36);
  const gymId = await gymAnlegen(page, `Ohne Langhantel ${token}`, `Köln ${token}`);
  await geraetErfassen(page, `Kabelzug ${token}`, /Kabelzug/);
  await geraetErfassen(page, `Kurzhanteln bis 30 kg ${token}`, /Freigewicht/, /Kurzhantel/);
  await geraetErfassen(page, `Beinpresse ${token}`, /Maschine/, /Beinpresse/);
  await abgeglichen(page);

  await vorschlagAnfordern(page, {
    gymId,
    source: 'initial',
    feedback: 'Muskelaufbau, 3 Tage, 60 Minuten, Fortgeschritten',
  });
  await expect(page.getByTestId('proposal-explanation')).not.toBeEmpty();
  nachweis(info, 'Vorschlag mit Gesamterklärung');
  const inhalt = await page.getByTestId('proposal-review').innerText();
  expect(inhalt).not.toMatch(/Langhantel|SZ-Stange/);
  // Zielgewichte in Schritten der Kurzhanteln (ganze oder halbe Kilo bis 30 kg)
  for (const [, wert] of inhalt.matchAll(/(\d+(?:,\d+)?) kg/g)) {
    const kg = Number(wert!.replace(',', '.'));
    expect(kg % 0.5).toBe(0);
  }
  nachweis(info, 'Keine Langhantelübung, Zielgewichte gerundet');
});
