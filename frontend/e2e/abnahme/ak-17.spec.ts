import { nachweis, test } from './abnahme';

/**
 * Abnahmekriterium 17: Training mit 5 Übungen und 15 Sätzen nur per Sprache, auch im Flugmodus, jeder Satz sichtbar
 * bestätigt, ein falsch verstandener Satz mit „Rückgängig“ korrigiert. Automatisiert mit Fake-Erkennung und echtem
 * Sprachmodell in `voice-commands.e2e.ts` und `voice-model.e2e.ts`; die Abnahme selbst ist manuell auf realen Geräten
 * mit Video (Studio-Test aus #127, Protokoll in docs/abnahme.md).
 */
test('AK 17: Training nur per Sprache im Flugmodus (manuell)', async ({ kiModus }, info) => {
  nachweis(info, `Lauf: ${kiModus}`);
  nachweis(
    info,
    'Automatisiert: voice-commands.e2e.ts, voice-model.e2e.ts; Abnahme manuell mit Video',
  );
  test.skip(true, 'manuelles Kriterium (M)');
});
