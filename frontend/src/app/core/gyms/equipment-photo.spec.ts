import { toGymEquipment } from './equipment';
import type { EquipmentCatalog } from './equipment-catalog';
import {
  type PhotoCandidate,
  confidenceLevel,
  photoCandidates,
  photoDevices,
  photoExisting,
  photoTypeIds,
  preselect,
  scaledSize,
} from './equipment-photo';

const CATALOG: EquipmentCatalog = {
  revision: 1,
  version: '1/1',
  deviceTypes: [
    {
      id: 'eq-leg-press-45',
      kindId: 'eq-machine',
      nameDe: 'Beinpresse 45°',
      nameEn: 'Leg press 45°',
      libraryEquipment: ['machine'],
      weightKind: 'plates',
      weightMin: null,
      weightMax: null,
      weightStep: null,
      adjustments: [],
      synonyms: [],
    },
  ],
  required: { 'eq-leg-press-45': ['x1', 'x2', 'gone'] },
  optional: {},
};

function candidate(deviceTypeId: string, confidence: number): PhotoCandidate {
  return {
    deviceTypeId,
    typeModelId: `model-${deviceTypeId}`,
    confidence,
    manufacturer: null,
    model: null,
    features: [],
    catalogModel: null,
  };
}

describe('equipment photo rules', () => {
  it('scales the long edge down to 1024 px and keeps small images', () => {
    expect(scaledSize(4032, 3024)).toEqual({ width: 1024, height: 768 });
    expect(scaledSize(3024, 4032)).toEqual({ width: 768, height: 1024 });
    expect(scaledSize(800, 600)).toEqual({ width: 800, height: 600 });
  });

  it('maps confidence to three levels', () => {
    expect(confidenceLevel(0.82)).toBe('high');
    expect(confidenceLevel(0.5)).toBe('medium');
    expect(confidenceLevel(0.1)).toBe('low');
  });

  it('keeps only types known to the mirror, with their exercises on this device', () => {
    const views = photoCandidates(
      {
        position: null,
        candidates: [candidate('eq-leg-press-45', 0.8), candidate('eq-removed', 0.5)],
      },
      CATALOG,
      'de',
      (id) => id !== 'gone',
    );
    expect(views).toHaveLength(1);
    expect(views[0].name).toBe('Beinpresse 45°');
    expect(views[0].level).toBe('high');
    expect(views[0].exerciseIds).toEqual(['x1', 'x2']);
    expect(
      photoCandidates(
        { position: null, candidates: [candidate('eq-leg-press-45', 1)] },
        null,
        'de',
      ),
    ).toEqual([]);
  });

  it('lists the devices of several photos in order and drops devices without known types', () => {
    const results = [
      {
        devices: [
          { position: 'vorne', candidates: [candidate('eq-leg-press-45', 0.8)] },
          { position: 'rechts', candidates: [candidate('eq-removed', 0.9)] },
        ],
      },
      { devices: [] },
      { devices: [{ position: null, candidates: [candidate('eq-leg-press-45', 0.2)] }] },
    ];
    const views = photoDevices(results, CATALOG, 'de');
    expect(views.map((view) => [view.key, view.photo, view.position])).toEqual([
      ['0-0', 1, 'vorne'],
      ['2-0', 3, null],
    ]);
    expect(photoTypeIds(results)).toEqual(new Set(['eq-leg-press-45', 'eq-removed']));
    // „Möglich“ und besser sind vorausgewählt, „unsicher“ nicht
    expect(preselect(views[0])).toBe('eq-leg-press-45');
    expect(preselect(views[1])).toBeNull();
  });

  it('finds devices of the recognized type already in the gym and counts them', () => {
    const item = (id: string, modelId: string, deviceTypeId: string | null, quantity = 1) =>
      toGymEquipment({ id, gymId: 'g1', modelId, deviceTypeId, quantity, name: id });
    const inventory = [
      item('a', 'cat-1', 'eq-leg-press-45', 2),
      item('b', 'model-eq-leg-press-45', 'eq-leg-press-45'),
      item('c', 'cat-2', 'eq-leg-press-45'),
      item('d', 'model-eq-hack-squat', 'eq-hack-squat', 3),
    ];
    // Ohne Herstellermodell zählen alle Geräte des Typs; „eines mehr“ bekommt das Typmodell
    const byType = photoExisting(candidate('eq-leg-press-45', 0.8), inventory);
    expect(byType?.count).toBe(4);
    expect(byType?.item.id).toBe('b');
    // Mit Herstellermodell nur dieses Modell und das Typmodell, andere Modelle desselben Typs nicht
    const byModel = photoExisting(
      {
        ...candidate('eq-leg-press-45', 0.8),
        catalogModel: { id: 'cat-1', name: 'Leg Press', manufacturer: 'Acme' },
      },
      inventory,
    );
    expect(byModel?.count).toBe(3);
    expect(byModel?.item.id).toBe('a');
    expect(photoExisting(candidate('eq-cable', 0.8), inventory)).toBeNull();
    expect(photoExisting(candidate('eq-leg-press-45', 0.8), [])).toBeNull();
  });
});
