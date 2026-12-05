import fixtures from '../../../../../docs/formate/gewichtsschritte-fixtures.json';
import type { GymEquipment } from './equipment';
import { deviceStep, roundToStep } from './weight-steps';

function device(id: string, name: string, weightStep: number | null): GymEquipment {
  return { id, gymId: 'g', name, weightStep } as unknown as GymEquipment;
}

describe('Gewichtsschritte vom Gerät (#86, FA-LOG-02)', () => {
  const equipment = [
    device('cable', 'Kabelturm', 2.5),
    device('stack', 'Latzug', 5),
    device('rack', 'Rack', null),
  ];
  const executable = [
    { exerciseId: 'row', equipmentIds: ['stack', 'cable', 'rack'], anywhere: false },
    { exerciseId: 'squat', equipmentIds: ['rack'], anywhere: false },
  ];

  it('nimmt das Gerät mit dem kleinsten Schritt, sonst das zuletzt genutzte', () => {
    expect(deviceStep('row', executable, equipment)).toEqual({
      kg: 2.5,
      device: 'Kabelturm',
      equipmentId: 'cable',
    });
    expect(deviceStep('row', executable, equipment, 'stack')).toMatchObject({ kg: 5 });
    expect(deviceStep('row', executable, equipment, 'gone')).toMatchObject({ kg: 2.5 });
  });

  it('liefert ohne Gerät mit Schrittweite oder ohne Ausführbarkeit `null`', () => {
    expect(deviceStep('squat', executable, equipment)).toBeNull();
    expect(deviceStep('curl', executable, equipment)).toBeNull();
    expect(deviceStep('row', null, equipment)).toBeNull();
  });

  it.each(fixtures.cases)(
    'rundet $valueKg kg auf $stepKg-kg-Schritte zu $expectedKg (FR-17, gemeinsame Fälle)',
    ({ valueKg, stepKg, expectedKg }) => {
      expect(roundToStep(valueKg, stepKg ?? undefined)).toBe(expectedKg);
    },
  );
});
