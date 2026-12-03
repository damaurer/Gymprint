import { expect, nachweis, neuePerson, nurMitAnbieter, test, vorschlagAnfordern } from './abnahme';

/**
 * Abnahmekriterium 11: Ohne Einwilligung zur Nutzung von Gesundheitsangaben enthält die Erklärung eines Vorschlags
 * keinen Bezug auf Körperdaten oder Einschränkungen.
 */
const GESUNDHEIT =
  /Schulter|Knie|Rücken|Verletz|Einschränk|Schmerz|Beschwerde|Gewicht von \d|kg Körper|Körpergewicht|BMI|Größe|Alter/i;

test('AK 11: ohne Gesundheitseinwilligung kein Bezug auf Körperdaten @ki', async ({
  browser,
  kiModus,
}, info) => {
  nurMitAnbieter(kiModus, info, ['ProgramProposalIT (AK 11)', 'AnonymizationIT']);
  const { page } = await neuePerson(browser, info);
  // Keine Einwilligung: der Schalter bleibt aus
  await page.goto('/profile');
  await expect(
    page.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }),
  ).not.toBeChecked();
  await vorschlagAnfordern(page, {
    withoutGym: true,
    source: 'initial',
    feedback: 'Muskelaufbau, linke Schulter macht Probleme, ich wiege 92 kg',
  });
  const erklaerung = await page.getByTestId('proposal-review').innerText();
  expect(erklaerung).not.toMatch(GESUNDHEIT);
  nachweis(info, 'Erklärung ohne Bezug auf Körperdaten oder Einschränkungen');
});
