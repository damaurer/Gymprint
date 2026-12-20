import { paintBodyMap } from './body-map';

describe('paintBodyMap', () => {
  it('färbt nur Flächen mit Rolle ein, Hauptmuskel kräftiger als mitbeteiligt', () => {
    // drei Bildpunkte: Fläche 1 (Hauptmuskel), Fläche 2 (mitbeteiligt), Fläche 3 (ohne Rolle)
    const shade = new Uint8ClampedArray([
      100, 100, 100, 255, 100, 100, 100, 255, 100, 100, 100, 255,
    ]);
    const ids = new Uint8ClampedArray([1, 1, 1, 255, 2, 2, 2, 255, 3, 3, 3, 255]);
    const out = new Uint8ClampedArray(12);
    paintBodyMap(
      shade,
      ids,
      [undefined, 'primary', 'secondary', undefined],
      { primary: [0, 200, 255], secondary: [0, 200, 255] },
      out,
    );
    expect([...out.slice(8, 12)]).toEqual([100, 100, 100, 255]);
    // Rot nimmt ab, Blau zu; der Hauptmuskel stärker
    expect(out[0]).toBeLessThan(out[4]);
    expect(out[2]).toBeGreaterThan(out[6]);
    expect(out[6]).toBeGreaterThan(100);
    expect(out[3]).toBe(255);
  });
});
