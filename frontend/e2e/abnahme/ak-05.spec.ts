import { nachweis, test } from './abnahme';

/**
 * Abnahmekriterium 5: Eine Erinnerung für 18:00 Uhr wird bei geschlossener App zugestellt. Zustellung durch die
 * Push-Dienste der Hersteller bei geschlossener App lässt sich im Browser-Test nicht nachstellen; nachgewiesen manuell
 * auf Android und iPhone mit installierter PWA (Protokoll in docs/abnahme.md). Planung und Versand ohne Doppelte prüfen
 * `ReminderIT` und `devices.e2e.ts` (Anzeige einer Nachricht des Push-Dienstes) im selben Lauf.
 */
test('AK 5: Erinnerung um 18:00 Uhr bei geschlossener App (manuell)', async ({ kiModus }, info) => {
  nachweis(info, `Lauf: ${kiModus}`);
  nachweis(info, 'Manuell auf realen Geräten, siehe Protokoll in docs/abnahme.md');
  test.skip(true, 'manuelles Kriterium (M)');
});
