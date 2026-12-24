import { toGymEquipment } from './equipment';
import type { EquipmentCatalog } from './equipment-catalog';
import {
  type PhotoCandidate,
  confidenceLevel,
  photoCandidates,
  photoDevices,
  photoExisting,
  photoGymOffer,
  photoTypeIds,
  photoValues,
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
  it('scales the long edge down to 1568 px and keeps small images', () => {
    expect(scaledSize(4032, 3024)).toEqual({ width: 1568, height: 1176 });
    expect(scaledSize(3024, 4032)).toEqual({ width: 1176, height: 1568 });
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
          {
            position: 'vorne',
            explanation: 'Beinpresse für Oberschenkel.',
            candidates: [candidate('eq-leg-press-45', 0.8)],
          },
          { position: 'rechts', candidates: [candidate('eq-removed', 0.9)] },
        ],
      },
      { devices: [] },
      { devices: [{ position: null, candidates: [candidate('eq-leg-press-45', 0.2)] }] },
    ];
    const views = photoDevices(results, CATALOG, 'de');
    expect(views.map((view) => [view.key, view.photo, view.position, view.explanation])).toEqual([
      ['0-0', 1, 'vorne', 'Beinpresse für Oberschenkel.'],
      ['2-0', 3, null, null],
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

  it('asks to add a recognized device to the active gym, or for one more when it is there', () => {
    const inventory = [
      toGymEquipment({
        id: 'a',
        gymId: 'g1',
        modelId: 'model-eq-leg-press-45',
        deviceTypeId: 'eq-leg-press-45',
        quantity: 2,
        name: 'Beinpresse',
      }),
    ];
    const gym = { id: 'g1', name: 'Studio', maintain: true };
    expect(photoGymOffer(candidate('eq-leg-press-45', 0.8), null, inventory)).toEqual({
      kind: 'noGym',
    });
    expect(
      photoGymOffer(candidate('eq-leg-press-45', 0.8), { ...gym, maintain: false }, inventory).kind,
    ).toBe('readOnly');
    const more = photoGymOffer(candidate('eq-leg-press-45', 0.8), gym, inventory);
    expect(more.kind === 'more' && more.existing.count).toBe(2);
    expect(photoGymOffer(candidate('eq-cable', 0.8), gym, inventory)).toEqual({
      kind: 'add',
      gym,
    });
  });

  it('numbers the photos of a whole-gym request across requests and keeps counts and read weights', () => {
    const devices = photoDevices(
      [
        {
          photoCount: 1,
          devices: [{ position: 'a', candidates: [candidate('eq-leg-press-45', 0.8)] }],
        },
        {
          photoCount: 3,
          devices: [
            {
              position: 'b',
              photos: [3, 1, 3, 7],
              count: 2,
              weights: { min: 5, max: 100, step: null },
              candidates: [candidate('eq-leg-press-45', 0.8)],
            },
            {
              position: 'c',
              weights: { min: null, max: null, step: 0 },
              candidates: [candidate('eq-leg-press-45', 0.8)],
            },
          ],
        },
      ],
      CATALOG,
      'de',
    );

    // Fotos der zweiten Anfrage zählen nach dem ersten weiter; fremde und doppelte Nummern fallen weg
    expect(devices.map((device) => device.photos)).toEqual([[1], [4, 2], [2]]);
    expect(devices.map((device) => device.photo)).toEqual([1, 4, 2]);
    expect(devices.map((device) => device.count)).toEqual([1, 2, 1]);
    expect(devices[1].weights).toEqual({ min: 5, max: 100, step: null });
    expect(devices[2].weights).toBeNull();
  });

  it('takes the weights read from the device first and fills gaps from the record', () => {
    const none = { weightMin: null, weightMax: null, weightStep: null };
    const type = { weightMin: 5, weightMax: 150, weightStep: 5 };
    const read = { count: 3, weights: { min: 7, max: 100, step: 7 } };

    // Der Gerätetyp nennt nur übliche Werte, am Gerät steht etwas anderes
    expect(photoValues(type, read, 99, 'Kraft')).toEqual({
      quantity: 3,
      area: 'Kraft',
      weightMin: 7,
      weightMax: 100,
      weightStep: 7,
    });
    // Nur die Abstufung war lesbar, der Rest kommt aus dem Datensatz
    expect(
      photoValues(type, { count: 1, weights: { min: null, max: null, step: 2.5 } }, 99),
    ).toMatchObject({ weightMin: 5, weightMax: 150, weightStep: 2.5 });
    // Der Datensatz widerspricht dem Abgelesenen: dann bleibt sein Wert weg
    expect(
      photoValues(type, { count: 1, weights: { min: null, max: 4, step: null } }, 99),
    ).toMatchObject({ weightMin: null, weightMax: 4, weightStep: 5 });
    // Ohne Gewichte auf dem Foto wie bisher; Anzahl höchstens wie am Gerät erlaubt
    expect(photoValues(type, { count: 150, weights: null }, 99)).toMatchObject({
      quantity: 99,
      ...type,
    });
    expect(photoValues(none, null, 99)).toMatchObject({ quantity: 1, ...none });
  });
});
