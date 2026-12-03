import { nachweis, test } from './abnahme';

/**
 * Abnahmekriterium 24: Eine an den KI-Anbieter gesendete Anfrage enthält in einer Prüfung mit Testdaten weder Name,
 * E-Mail, Gym-Name, Adresse noch Datumsangaben. Geprüft am Mitschnitt des Anbieters: `AnonymizationIT` legt eine
 * Person mit eindeutigen Markierungen an und durchsucht jede Anfrage jeder Aufgabe und jedes Werkzeugs (`AiCanary`).
 * Gegen einen echten Anbieter gibt es keinen Mitschnitt; deshalb kein Browser-Ablauf.
 */
test('AK 24: Anfrage an den Anbieter ohne personenbezogene Angaben', async ({ kiModus }, info) => {
  nachweis(info, `Lauf: ${kiModus}`);
  nachweis(info, 'Mitschnitt am Stub: AnonymizationIT (AK 24, alle Aufgaben und Werkzeuge)');
  test.skip(true, 'Nachweis über AnonymizationIT im nächtlichen Lauf');
});
