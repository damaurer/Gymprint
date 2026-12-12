import catalog from '../../../../../docs/daten/geraetetypen.json';
import { ICON_NAMES } from '../../shared/icon/icon-names';
import { EQUIPMENT_TYPE_IDS } from './equipment';
import { DEVICE_TYPE_PICTOGRAMS, KIND_PICTOGRAMS, equipmentPictogram } from './equipment-pictogram';

const TYPES = catalog.deviceTypes as readonly { id: string; kind: string }[];

describe('equipmentPictogram', () => {
  it('ordnet jedem Gerätetyp außer Maschinen ein eigenes Symbol zu', () => {
    const missing = TYPES.filter(
      (type) => type.kind !== 'eq-machine' && !DEVICE_TYPE_PICTOGRAMS[type.id],
    ).map((type) => type.id);
    expect(missing).toEqual([]);
  });

  it('kennt nur Gerätetypen aus dem Katalog und Symbole aus dem Sprite', () => {
    const ids = new Set(TYPES.map((type) => type.id));
    expect(Object.keys(DEVICE_TYPE_PICTOGRAMS).filter((id) => !ids.has(id))).toEqual([]);
    const icons = new Set<string>(ICON_NAMES);
    const used = [...Object.values(DEVICE_TYPE_PICTOGRAMS), ...Object.values(KIND_PICTOGRAMS)];
    expect(used.filter((name) => !icons.has(name))).toEqual([]);
    expect(Object.keys(KIND_PICTOGRAMS).sort()).toEqual([...EQUIPMENT_TYPE_IDS].sort());
  });

  it('nimmt den feinen Typ vor der Art und fällt sonst auf die Art zurück', () => {
    expect(equipmentPictogram({ typeId: 'eq-free-weight', deviceTypeId: 'eq-kettlebells' })).toBe(
      'device-kettlebell',
    );
    expect(equipmentPictogram({ typeId: 'eq-machine', deviceTypeId: 'eq-leg-press-45' })).toBe(
      'device-machine',
    );
    expect(equipmentPictogram({ typeId: 'eq-cardio', deviceTypeId: null })).toBe('device-cardio');
    expect(equipmentPictogram({ typeId: 'eq-cable', deviceTypeId: 'eq-unbekannt' })).toBe(
      'device-cable',
    );
    expect(equipmentPictogram({ typeId: 'unbekannt' })).toBe('device-other');
  });
});
