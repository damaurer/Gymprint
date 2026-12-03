import type { EquipmentCatalog } from './equipment-catalog';
import {
  type ManufacturerModel,
  manufacturerRows,
  matchManufacturers,
  stockGroups,
  templateRows,
} from './gym-stock';

const CATALOG: EquipmentCatalog = {
  revision: 1,
  version: '1/1/1',
  deviceTypes: [
    {
      id: 'eq-lat-pulldown',
      kindId: 'eq-machine',
      nameDe: 'Latzug',
      nameEn: 'Lat pulldown',
      libraryEquipment: ['machine'],
      weightKind: 'stack',
      weightMin: 5,
      weightMax: 150,
      weightStep: 5,
      adjustments: [],
      synonyms: [],
    },
  ],
  required: { 'eq-lat-pulldown': ['x1'] },
  optional: {},
};

function model(id: string, name: string, status: 'current' | 'discontinued'): ManufacturerModel {
  return {
    id,
    version: 1,
    name,
    typeId: 'eq-machine',
    deviceTypeId: 'eq-lat-pulldown',
    modelText: null,
    productLine: null,
    weightKind: 'stack',
    weightMin: 5,
    weightMax: 100,
    weightStep: 5,
    status,
    manufacturerId: 'mf1',
    sourceId: 's1',
    sourceAsOf: '2026-11-30',
    exerciseIds: [],
  };
}

describe('gym-stock (#135)', () => {
  it('builds template rows as type models with default quantity and skips unknown types', () => {
    const rows = templateRows(
      {
        id: 'tpl-x',
        nameDe: 'X',
        nameEn: 'X',
        descriptionDe: '',
        descriptionEn: '',
        items: [
          {
            deviceTypeId: 'eq-lat-pulldown',
            modelId: 'm-lat',
            quantity: 2,
            areaDe: 'Maschinen',
            areaEn: 'Machines',
          },
          { deviceTypeId: 'eq-unknown', modelId: 'm-u', quantity: 1, areaDe: 'A', areaEn: 'A' },
        ],
      },
      CATALOG,
      'en',
    );
    expect(rows).toHaveLength(1);
    expect(rows[0].model).toMatchObject({
      id: 'm-lat',
      name: 'Lat pulldown',
      origin: 'type',
      deviceTypeId: 'eq-lat-pulldown',
      exerciseIds: ['x1'],
      weightMax: 150,
    });
    expect(rows[0].values).toEqual({ quantity: 2, area: 'Machines' });
    expect(rows[0].checked).toBe(false);
  });

  it('puts discontinued models last and keeps them selectable', () => {
    const rows = manufacturerRows(
      'mf1',
      'Beispielwerk',
      [
        model('a', 'Zeta', 'current'),
        model('b', 'Alpha', 'discontinued'),
        model('c', 'Beta', 'current'),
      ],
      CATALOG,
      'de',
      () => 'Maschinen',
    );
    expect(rows.map((row) => row.model.name)).toEqual(['Beta', 'Zeta', 'Alpha']);
    expect(rows[2].discontinued).toBe(true);
    expect(rows[0].typeName).toBe('Latzug');
    expect(rows[0].model).toMatchObject({
      origin: 'manufacturer',
      manufacturerText: 'Beispielwerk',
    });
    expect(stockGroups(rows)).toHaveLength(1);
  });

  it('matches manufacturers by name and alias, name prefix first', () => {
    const makers = [
      { id: '1', name: 'Gym80', aliases: [], models: 3 },
      { id: '2', name: 'Beispielwerk', aliases: ['BW Fitness'], models: 1 },
      { id: '3', name: 'Fitness Pro', aliases: [], models: 1 },
    ];
    expect(matchManufacturers(makers, 'fit').map((m) => m.id)).toEqual(['3', '2']);
    expect(matchManufacturers(makers, 'GYM').map((m) => m.id)).toEqual(['1']);
    expect(matchManufacturers(makers, '  ')).toEqual([]);
  });
});
