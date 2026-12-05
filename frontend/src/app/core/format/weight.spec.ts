import { KG_PER_LB, kgToUnit, normalizeKg, roundTenth, unitToKg } from './weight';

describe('weight', () => {
  it('rounds half up to one decimal without binary drift', () => {
    expect(roundTenth(82.25)).toBe(82.3);
    expect(roundTenth(0.05)).toBe(0.1);
    expect(roundTenth(1.005)).toBe(1);
    expect(roundTenth(-2.25)).toBe(-2.3);
    expect(roundTenth(0)).toBe(0);
    expect(normalizeKg(100.04)).toBe(100);
  });

  it('converts between kg and lb', () => {
    expect(kgToUnit(100, 'lb')).toBe(220.5);
    expect(kgToUnit(82.5, 'kg')).toBe(82.5);
    expect(unitToKg(220.5, 'lb')).toBe(100);
    expect(unitToKg(45, 'lb')).toBe(20.4);
    expect(KG_PER_LB).toBe(0.45359237);
  });

  it('keeps every stored kg value through 100 unit switches', () => {
    for (let tenths = 0; tenths <= 5000; tenths++) {
      const stored = tenths / 10;
      let kg = stored;
      for (let i = 0; i < 100; i++)
        kg = unitToKg(kgToUnit(kg, i % 2 ? 'kg' : 'lb'), i % 2 ? 'kg' : 'lb');
      expect(kg).toBe(stored);
    }
  });
});
