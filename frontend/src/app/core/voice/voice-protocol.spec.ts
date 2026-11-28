import { dictationPrompt, maxTextTokens, transcribeChunks, voicePrompt } from './voice-protocol';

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

  it('teilt lange Spracheingaben in Stücke unter 30 s (#114)', () => {
    const lengths = (seconds: number) =>
      transcribeChunks(new Float32Array(Math.round(seconds * 16_000))).map(
        (chunk) => chunk.length / 16_000,
      );
    expect(lengths(12)).toEqual([12]);
    expect(lengths(28.4)).toEqual([28.4]);
    expect(lengths(60)).toEqual([28, 28, 4]);
    // Ein winziger Rest bleibt am vorigen Stück
    expect(lengths(56.3)).toEqual([28, 28.3]);
  });

  it('nimmt Begriffe des Kontexts in den Anfangskontext der Spracheingabe (#114)', () => {
    const prompt = dictationPrompt('de', ['Bankdrücken', 'Kreuzheben', 'Bankdrücken']);
    expect(prompt).toContain('Muskelaufbau');
    expect(prompt).toContain('Dienstag');
    expect(prompt.match(/Bankdrücken/g)).toHaveLength(1);
    expect(prompt).toContain('Kreuzheben');
    expect(dictationPrompt('en', [])).toContain('Monday');
    expect(
      dictationPrompt(
        'de',
        Array.from({ length: 100 }, (_, i) => `Übung ${i}`),
      ).length,
    ).toBeLessThanOrEqual(400);
  });
});
