import type { IconName } from '../../shared/icon/icon-names';
import type { EquipmentTypeId } from './equipment';

/**
 * Bild eines Geräts in Listen und am Gerät: ein Symbol je Gerätetyp (`docs/daten/geraetetypen.json`), ohne Fotos
 * (Nachtrag ADR 0109). Gilt für alle Geräte gleich, ob per Foto, Suche, Vorlage oder Hersteller übernommen, und offline,
 * weil das Symbol im Sprite liegt.
 */
export type EquipmentPictogram = Extract<IconName, `device-${string}`>;

/** Zuordnung je feinem Gerätetyp; ein neuer Typ ohne Eintrag fällt auf seine Art zurück (Test prüft die Datei). */
export const DEVICE_TYPE_PICTOGRAMS: Readonly<Record<string, EquipmentPictogram>> = {
  'eq-dumbbells': 'device-dumbbell',
  'eq-dumbbells-adjustable': 'device-dumbbell',
  'eq-barbell-olympic': 'device-barbell',
  'eq-barbell-fixed': 'device-barbell',
  'eq-ez-bar': 'device-barbell',
  'eq-ez-bar-fixed': 'device-barbell',
  'eq-trap-bar': 'device-barbell',
  'eq-safety-squat-bar': 'device-barbell',
  'eq-multigrip-bar': 'device-barbell',
  'eq-axle-bar': 'device-barbell',
  'eq-landmine': 'device-barbell',
  'eq-lifting-platform': 'device-barbell',
  'eq-kettlebells': 'device-kettlebell',
  'eq-weight-plates': 'device-plate',
  'eq-medicine-balls': 'device-ball',
  'eq-slam-balls': 'device-ball',
  'eq-wall-balls': 'device-ball',
  'eq-exercise-ball': 'device-ball',
  'eq-sandbag': 'device-sled',
  'eq-weight-vest': 'device-other',
  'eq-dip-belt': 'device-other',
  'eq-flat-bench': 'device-bench',
  'eq-adjustable-bench': 'device-bench',
  'eq-decline-bench': 'device-bench',
  'eq-preacher-bench': 'device-bench',
  'eq-bench-press-station': 'device-bench',
  'eq-incline-bench-press-station': 'device-bench',
  'eq-decline-bench-press-station': 'device-bench',
  'eq-ab-bench': 'device-bench',
  'eq-back-extension-bench': 'device-bench',
  'eq-glute-ham-developer': 'device-bench',
  'eq-power-rack': 'device-rack',
  'eq-half-rack': 'device-rack',
  'eq-squat-rack': 'device-rack',
  'eq-smith-machine': 'device-rack',
  'eq-lat-pulldown': 'device-cable',
  'eq-cable-tower': 'device-cable',
  'eq-cable-crossover': 'device-cable',
  'eq-functional-trainer': 'device-cable',
  'eq-low-row': 'device-cable',
  'eq-lat-row-combo': 'device-cable',
  'eq-multi-station': 'device-cable',
  'eq-treadmill': 'device-treadmill',
  'eq-curved-treadmill': 'device-treadmill',
  'eq-bike-upright': 'device-bike',
  'eq-bike-recumbent': 'device-bike',
  'eq-bike-indoor': 'device-bike',
  'eq-air-bike': 'device-bike',
  'eq-arm-ergometer': 'device-bike',
  'eq-rower': 'device-rower',
  'eq-ski-erg': 'device-cardio',
  'eq-elliptical': 'device-cardio',
  'eq-stair-climber': 'device-cardio',
  'eq-stepmill': 'device-cardio',
  'eq-vertical-climber': 'device-cardio',
  'eq-pull-up-bar': 'device-pull-up',
  'eq-dip-station': 'device-pull-up',
  'eq-power-tower': 'device-pull-up',
  'eq-captains-chair': 'device-pull-up',
  'eq-gymnastic-rings': 'device-pull-up',
  'eq-suspension-trainer': 'device-pull-up',
  'eq-resistance-bands': 'device-band',
  'eq-battle-rope': 'device-rope',
  'eq-jump-rope': 'device-rope',
  'eq-climbing-rope': 'device-rope',
  'eq-sled': 'device-sled',
  'eq-sledgehammer': 'device-sled',
  'eq-tire': 'device-sled',
  'eq-atlas-stones': 'device-sled',
  'eq-log': 'device-sled',
  'eq-yoke': 'device-sled',
  'eq-keg': 'device-sled',
  'eq-farmers-handles': 'device-sled',
  'eq-chains': 'device-sled',
  'eq-rickshaw': 'device-sled',
  'eq-plyo-box': 'device-box',
  'eq-step-platform': 'device-box',
  'eq-foam-roller': 'device-mat',
  'eq-mat': 'device-mat',
  'eq-stretching-station': 'device-mat',
  'eq-balance-board': 'device-mat',
  'eq-ab-wheel': 'device-other',
  'eq-wrist-roller': 'device-other',
  'eq-agility-set': 'device-other',
  'eq-heavy-bag': 'device-other',
  'eq-neck-harness': 'device-other',
};

/** Rückfall je Art, wenn der feine Typ fehlt (Mitgliederdatensätze ohne Typ) oder unbekannt ist. */
export const KIND_PICTOGRAMS: Readonly<Record<EquipmentTypeId, EquipmentPictogram>> = {
  'eq-free-weight': 'device-dumbbell',
  'eq-machine': 'device-machine',
  'eq-cable': 'device-cable',
  'eq-cardio': 'device-cardio',
  'eq-other': 'device-other',
};

export function equipmentPictogram(device: {
  readonly typeId: string;
  readonly deviceTypeId?: string | null;
}): EquipmentPictogram {
  const byType = device.deviceTypeId ? DEVICE_TYPE_PICTOGRAMS[device.deviceTypeId] : undefined;
  return byType ?? KIND_PICTOGRAMS[device.typeId as EquipmentTypeId] ?? 'device-other';
}
