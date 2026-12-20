import { BODY_CODE, GAP_CODE, paintBodyMap } from './body-map';

const COLORS = {
  base: [40, 40, 40],
  muscle: [80, 80, 80],
  line: [10, 10, 10],
  primary: [0, 200, 250],
  secondary: [0, 100, 125],
} as const;

describe('paintBodyMap', () => {
  it('lässt den Hintergrund durchsichtig, malt Körper und Fugen flach und färbt Muskeln nach ihrer Rolle', () => {
    // Bildpunkte: Hintergrund, Körper, Fuge, Fläche 1 (Hauptmuskel), Fläche 2 (mitbeteiligt), Fläche 3 (neutral)
    const codes = [0, BODY_CODE, GAP_CODE, 1, 2, 3];
    const source = new Uint8ClampedArray(codes.flatMap((code) => [code, 128, 0, 255]));
    const out = new Uint8ClampedArray(source.length);
    paintBodyMap(source, [undefined, 'primary', 'secondary', undefined], COLORS, out);
    const pixel = (index: number) => [...out.slice(index * 4, index * 4 + 4)];
    expect(pixel(0)[3]).toBe(0);
    expect(pixel(1)).toEqual([40, 40, 40, 255]);
    expect(pixel(2)).toEqual([10, 10, 10, 255]);
    // Hauptmuskel heller als mitbeteiligt, beide farbig; ohne Rolle grau
    expect(pixel(3)[2]).toBeGreaterThan(pixel(4)[2]);
    expect(pixel(3)[0]).toBe(0);
    expect(pixel(5)[0]).toBe(pixel(5)[2]);
  });
});
