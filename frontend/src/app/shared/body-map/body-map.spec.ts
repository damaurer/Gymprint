import { paintBodyMap } from './body-map';

const COLORS = { primary: [0, 200, 250], secondary: [0, 100, 125] } as const;

describe('paintBodyMap', () => {
  it('übernimmt die Figur und färbt nur Muskeln mit Rolle ein, Hauptmuskeln kräftiger', () => {
    // Bildpunkte: Hintergrund (durchsichtig), Fläche 1 (Hauptmuskel), Fläche 2 (mitbeteiligt), Fläche 3 (ohne Rolle)
    const shade = new Uint8ClampedArray([
      0,
      0,
      0,
      0,
      ...[1, 2, 3].flatMap(() => [120, 120, 120, 255]),
    ]);
    const ids = new Uint8ClampedArray([0, 1, 2, 3].flatMap((id) => [id, id, id, 255]));
    const out = new Uint8ClampedArray(shade.length);
    paintBodyMap(shade, ids, [undefined, 'primary', 'secondary', undefined], COLORS, out);
    const pixel = (index: number) => [...out.slice(index * 4, index * 4 + 4)];
    expect(pixel(0)).toEqual([0, 0, 0, 0]);
    expect(pixel(3)).toEqual([120, 120, 120, 255]);
    // farbig: Blau über Rot, Hauptmuskel näher an der Farbe als mitbeteiligt
    expect(pixel(1)[2]).toBeGreaterThan(pixel(1)[0]);
    expect(pixel(1)[0]).toBeLessThan(pixel(2)[0]);
    expect(pixel(1)[3]).toBe(255);
  });
});
