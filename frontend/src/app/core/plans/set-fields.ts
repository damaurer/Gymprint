import type { WeightUnit } from '../format/weight';
import { PLAN_LIMITS, type IntensityUnit, type PlanExercise, type SetTemplate } from './plan';

/** Erfassungsarten (docs/01 §5a), gleich mit `TrackingType` auf dem Server. „Einseitig“ ist ein eigenes Kennzeichen. */
export const TRACKING_TYPES = [
  'reps_weight',
  'reps_bodyweight',
  'reps_assisted',
  'hold_time',
  'interval',
  'endurance',
  'weight_distance',
] as const;
export type TrackingType = (typeof TRACKING_TYPES)[number];

/** Zahlenfelder einer Satzvorlage, die der Konfigurator bearbeitet. */
export type SetField =
  | 'weightKg'
  | 'reps'
  | 'durationSeconds'
  | 'distanceMeters'
  | 'rounds'
  | 'intensityValue'
  | 'restSeconds';

/** Bedeutung des Gewichtsfelds: Last, Zusatzgewicht (FA-CONF-02) oder Unterstützung (FA-TYPE-09). */
export type WeightRole = 'load' | 'added' | 'assist';

/**
 * Planwerte je Erfassungsart (docs/01 §5a). `required` steht in jedem Satz (mit Startwert), `optional` darf leer
 * bleiben („+ Zusatzgewicht“). `oneOf` verlangt mindestens eins (Ausdauer: Dauer und/oder Distanz) bzw. genau eins
 * (`exclusive`, Gewicht und Strecke: Distanz oder Zeit). Felder außerhalb der Liste bleiben leer.
 */
export interface TrackingSpec {
  readonly fields: readonly SetField[];
  readonly required: readonly SetField[];
  readonly oneOf?: readonly SetField[];
  readonly exclusive?: boolean;
  readonly weightRole?: WeightRole;
  /** Werte je Seite möglich (FA-TYPE-07). */
  readonly sides: boolean;
  /** Intensität je Phase (FA-TYPE-04): Arbeitsphase im Satz, Pausenphase als Parameter `restIntensity`. */
  readonly phaseIntensity?: boolean;
}

export const TRACKING_SPECS: Readonly<Record<TrackingType, TrackingSpec>> = {
  reps_weight: {
    fields: ['weightKg', 'reps', 'restSeconds'],
    required: ['reps', 'restSeconds'],
    weightRole: 'load',
    sides: true,
  },
  reps_bodyweight: {
    fields: ['reps', 'weightKg', 'restSeconds'],
    required: ['reps', 'restSeconds'],
    weightRole: 'added',
    sides: true,
  },
  reps_assisted: {
    fields: ['weightKg', 'reps', 'restSeconds'],
    required: ['reps', 'restSeconds'],
    weightRole: 'assist',
    sides: true,
  },
  hold_time: {
    fields: ['durationSeconds', 'weightKg', 'restSeconds'],
    required: ['durationSeconds', 'restSeconds'],
    weightRole: 'added',
    sides: true,
  },
  interval: {
    fields: ['durationSeconds', 'restSeconds', 'rounds', 'intensityValue'],
    required: ['durationSeconds', 'restSeconds', 'rounds'],
    sides: false,
    phaseIntensity: true,
  },
  endurance: {
    fields: ['durationSeconds', 'distanceMeters', 'intensityValue'],
    required: [],
    oneOf: ['durationSeconds', 'distanceMeters'],
    sides: false,
  },
  weight_distance: {
    fields: ['weightKg', 'distanceMeters', 'durationSeconds', 'restSeconds'],
    required: ['restSeconds'],
    oneOf: ['distanceMeters', 'durationSeconds'],
    exclusive: true,
    weightRole: 'load',
    sides: false,
  },
};

/** Parameter der Planübung für die Intensität der Pausenphase eines Intervalls (Einheit wie die Arbeitsphase). */
export const REST_INTENSITY_PARAM = 'restIntensity';

/** Startwerte je Feld; Dauer, Distanz und Pause hängen von der Art ab. */
const DEFAULTS: Readonly<Record<TrackingType, Partial<Record<SetField, number>>>> = {
  reps_weight: { weightKg: 20, reps: 10, restSeconds: 90 },
  reps_bodyweight: { reps: 10, weightKg: 5, restSeconds: 90 },
  reps_assisted: { weightKg: 20, reps: 10, restSeconds: 90 },
  hold_time: { durationSeconds: 30, weightKg: 5, restSeconds: 60 },
  interval: { durationSeconds: 20, restSeconds: 10, rounds: 8, intensityValue: 5 },
  endurance: { durationSeconds: 1200, distanceMeters: 3000, intensityValue: 5 },
  weight_distance: { weightKg: 20, distanceMeters: 20, durationSeconds: 30, restSeconds: 90 },
};

export function isTrackingType(value: string | undefined): value is TrackingType {
  return (TRACKING_TYPES as readonly string[]).includes(value ?? '');
}

/** Erfassungsart einer Planübung: eigene Wahl, sonst die Standardart der Übung, sonst Wiederholungen mit Gewicht. */
export function trackingTypeOf(
  exercise: Pick<PlanExercise, 'trackingType'>,
  fallback?: string,
): TrackingType {
  if (isTrackingType(exercise.trackingType)) return exercise.trackingType;
  return isTrackingType(fallback) ? fallback : 'reps_weight';
}

export function defaultValue(type: TrackingType, field: SetField): number {
  return DEFAULTS[type][field] ?? 0;
}

/**
 * Bringt einen Satz in die Form der Erfassungsart: fremde Felder fallen weg, Pflichtfelder bekommen ihren Startwert,
 * Dauer/Distanz nach `oneOf`. Die Seite bleibt nur, wenn die Art Werte je Seite kennt.
 */
export function shapeSet(set: SetTemplate, type: TrackingType): SetTemplate {
  const spec = TRACKING_SPECS[type];
  const result: Record<string, unknown> = {};
  for (const field of spec.fields) if (set[field] !== undefined) result[field] = set[field];
  for (const field of spec.required) result[field] ??= defaultValue(type, field);
  if (spec.oneOf) {
    const present = spec.oneOf.filter((field) => result[field] !== undefined);
    if (present.length === 0) result[spec.oneOf[0]!] = defaultValue(type, spec.oneOf[0]!);
    if (spec.exclusive && present.length > 1)
      for (const field of present.slice(1)) delete result[field];
  }
  if (result['intensityValue'] !== undefined)
    result['intensityUnit'] = set.intensityUnit ?? 'level';
  if (spec.sides && set.side) result['side'] = set.side;
  return result as SetTemplate;
}

/** Ob die Sätze je Seite geplant sind (Paare links/rechts, FA-TYPE-07). */
export function isUnilateral(sets: readonly SetTemplate[]): boolean {
  return sets.some((set) => set.side !== undefined);
}

/** Ein Satz, wie ihn die Person sieht: einseitig ein Paar aus linker und rechter Seite. */
export interface SetRow {
  readonly left: SetTemplate;
  readonly right?: SetTemplate;
}

/** Fasst die Satzvorlagen zu Zeilen zusammen; einseitig je links und rechts, eine fehlende Seite wird ergänzt. */
export function toRows(sets: readonly SetTemplate[]): SetRow[] {
  if (!isUnilateral(sets)) return sets.map((set) => ({ left: set }));
  const rows: SetRow[] = [];
  for (let i = 0; i < sets.length; i++) {
    const set = sets[i]!;
    const next = sets[i + 1];
    if (set.side !== 'right' && next?.side === 'right') {
      rows.push({ left: { ...set, side: 'left' }, right: next });
      i++;
    } else {
      const base = { ...set, side: undefined };
      rows.push({
        left: { ...base, side: 'left', restSeconds: 0 },
        right: { ...base, side: 'right' },
      });
    }
  }
  return rows;
}

export function fromRows(rows: readonly SetRow[]): SetTemplate[] {
  return rows.flatMap((row) => (row.right ? [row.left, row.right] : [row.left]));
}

/** Höchstzahl sichtbarer Sätze; einseitig zählen beide Seiten gegen die Grenze von 30 Satzvorlagen. */
export function maxRows(unilateral: boolean): number {
  return unilateral ? Math.floor(PLAN_LIMITS.sets / 2) : PLAN_LIMITS.sets;
}

/**
 * Schaltet Werte je Seite ein oder aus. Ein: jede Zeile wird zu links (ohne Pause, die Seite wechselt sofort) und
 * rechts (mit der Pause des Satzes). Aus: es bleiben die Werte der linken Seite mit der Pause der rechten.
 */
export function withSides(sets: readonly SetTemplate[], on: boolean): SetTemplate[] {
  if (on === isUnilateral(sets)) return sets.slice();
  if (on) {
    return sets.slice(0, maxRows(true)).flatMap((set) => [
      { ...set, side: 'left' as const, restSeconds: 0 },
      { ...set, side: 'right' as const },
    ]);
  }
  return toRows(sets).map((row) => {
    const left: SetTemplate = { ...row.left };
    delete (left as { side?: unknown }).side;
    const rest = row.right?.restSeconds ?? left.restSeconds;
    return rest === undefined ? left : { ...left, restSeconds: rest };
  });
}

/**
 * Wechselt die Erfassungsart (FA-TYPE-03): Satzzahl, Pause und passende Werte bleiben, alles andere wird nach der
 * neuen Art geformt. Ohne Seiten in der neuen Art werden Paare zu einem Satz.
 */
export function convertSets(sets: readonly SetTemplate[], to: TrackingType): SetTemplate[] {
  const base = TRACKING_SPECS[to].sides ? sets : withSides(sets, false);
  const shaped = base.map((set) => shapeSet(set, to));
  return shaped.length > 0 ? shaped : [shapeSet({}, to)];
}

/** Wechselt die Erfassungsart einer Planübung; ohne Pausenintensität entfällt auch ihr Parameter. */
export function changeTrackingType(exercise: PlanExercise, to: TrackingType): PlanExercise {
  const params = { ...(exercise.params ?? {}) };
  if (!TRACKING_SPECS[to].phaseIntensity) delete params[REST_INTENSITY_PARAM];
  const next: PlanExercise = {
    ...exercise,
    trackingType: to,
    sets: convertSets(exercise.sets, to),
    params: Object.keys(params).length > 0 ? params : undefined,
  };
  if (!next.params) delete (next as { params?: unknown }).params;
  return next;
}

/** Vorlagen für Intervalle (FA-TYPE-04): Arbeitszeit/Pausenzeit × Runden. */
export interface IntervalPreset {
  readonly key: string;
  readonly work: number;
  readonly rest: number;
  readonly rounds: number;
}

export const INTERVAL_PRESETS: readonly IntervalPreset[] = [
  { key: 'tabata', work: 20, rest: 10, rounds: 8 },
  { key: 'hiit', work: 40, rest: 20, rounds: 10 },
  { key: 'minute', work: 60, rest: 60, rounds: 10 },
];

export function applyIntervalPreset(set: SetTemplate, preset: IntervalPreset): SetTemplate {
  return {
    ...set,
    durationSeconds: preset.work,
    restSeconds: preset.rest,
    rounds: preset.rounds,
  };
}

export function matchesPreset(set: SetTemplate, preset: IntervalPreset): boolean {
  return (
    set.durationSeconds === preset.work &&
    set.restSeconds === preset.rest &&
    set.rounds === preset.rounds
  );
}

export const INTENSITY_UNITS: readonly IntensityUnit[] = ['level', 'watt', 'kmh'];

/**
 * Schrittweite der Gewichtseingabe je Equipment-Klasse, wenn kein Gerät im Gym einen Schritt vorgibt (#86, `weight-steps.ts`). In lb
 * gerundete übliche Scheiben- und Hantelschritte.
 */
const WEIGHT_STEPS: Readonly<Record<string, Readonly<Record<WeightUnit, number>>>> = {
  barbell: { kg: 2.5, lb: 5 },
  ez_bar: { kg: 2.5, lb: 5 },
  trap_bar: { kg: 2.5, lb: 5 },
  dumbbell: { kg: 2, lb: 5 },
  kettlebell: { kg: 4, lb: 5 },
  cable: { kg: 2.5, lb: 5 },
  machine: { kg: 5, lb: 10 },
  medicine_ball: { kg: 1, lb: 2 },
  bodyweight: { kg: 1.25, lb: 2.5 },
  pull_up_bar: { kg: 1.25, lb: 2.5 },
  rings: { kg: 1.25, lb: 2.5 },
  sled: { kg: 5, lb: 10 },
  strongman_implement: { kg: 5, lb: 10 },
};

export function weightStep(equipment: string | undefined, unit: WeightUnit): number {
  return (WEIGHT_STEPS[equipment ?? ''] ?? { kg: 2.5, lb: 5 })[unit];
}

/** Schrittweite der übrigen Felder; Distanz bei Ausdauer in 100 m, sonst in 5 m. */
export function fieldStep(field: SetField, type: TrackingType): number {
  switch (field) {
    case 'durationSeconds':
      return type === 'endurance' ? 60 : 5;
    case 'restSeconds':
      return type === 'interval' ? 5 : 15;
    case 'distanceMeters':
      return type === 'endurance' ? 100 : 5;
    case 'intensityValue':
      return 1;
    default:
      return 1;
  }
}

/** Obergrenzen der Eingaben; der Server (`PlanCodec`) erlaubt mindestens so viel. */
export function fieldMin(field: SetField): number {
  return field === 'rounds' || field === 'reps' ? 1 : 0;
}

export function fieldMax(field: SetField): number {
  switch (field) {
    case 'weightKg':
      return 1000;
    case 'reps':
      return 999;
    case 'durationSeconds':
      return 6 * 3600;
    case 'distanceMeters':
      return 100_000;
    case 'rounds':
      return 99;
    case 'restSeconds':
      return 3600;
    default:
      return 9999;
  }
}
