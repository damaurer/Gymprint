import { maxTextTokens, voicePrompt } from './voice-protocol';

describe('voice-protocol', () => {
  it('begrenzt den erzeugten Text nach der Länge des Tons (Prüfung #74)', () => {
    // Messung mit 2 s Rauschen: eine Halluzination kann nicht bis 448 Token laufen
    expect(maxTextTokens(32_000)).toBe(32);
    // Sprechtaste, 15 s: genug für einen langen Satz
    expect(maxTextTokens(240_000)).toBe(136);
    expect(maxTextTokens(16_000 * 120)).toBe(448);
  });

  it('hält den Anfangskontext kurz', () => {
    expect(voicePrompt('de', Array(100).fill('Bankdrücken')).length).toBeLessThanOrEqual(400);
  });
});
