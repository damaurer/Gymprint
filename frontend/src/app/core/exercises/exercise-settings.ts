import type { LocalRecord } from '../offline/local-db';
import type { PlanExercise, SetTemplate } from '../plans/plan';
import {
  REST_INTENSITY_PARAM,
  TRACKING_SPECS,
  convertSets,
  isTrackingType,
  isUnilateral,
  shapeSet,
  trackingTypeOf,
  withSides,
  type TrackingType,
} from '../plans/set-fields';
import type { TimerMode } from '../workout/set-timer';

/** Namen im Sync-Protokoll und der lokalen Tabellen (`ExerciseSettingSyncHandler`, `EquipmentSettingSyncHandler`). */
export const EXERCISE_SETTING_ENTITY = 'exercise-setting';
export const EQUIPMENT_SETTING_ENTITY = 'equipment-setting';

/** Woher der letzte Stand kommt (docs/02 §3.3). */
export type SettingSource = 'workout' | 'configurator' | 'agent';

/** Grenzen wie `SettingValues` auf dem Server. */
export const SETTING_LIMITS = {
  entries: 20,
  entryText: 40,
  setCount: 30,
  restSeconds: 3600,
} as const;

/**
 * Parameter der Erfassungsart in einer Übungseinstellung (FA-SET-EX-01, ADR 0044): Werte je Seite, Intervall
 * (Arbeits- und Pausenzeit, Runden), Intensität der Pausenphase und Countdown oder Stoppuhr beim Halten.
 */
export interface SettingParams {
  readonly unilateral?: boolean;
  readonly intervalWork?: number;
  readonly intervalRest?: number;
  readonly intervalRounds?: number;
  readonly restIntensity?: number;
  readonly timerMode?: TimerMode;
}

/** Übungseinstellung (`UserExerciseSetting`); leere Felder heißen „nicht festgelegt“. */
export interface ExerciseSetting {
  readonly id: string;
  readonly exerciseId: string;
  readonly trackingType?: TrackingType;
  readonly params?: SettingParams;
  readonly setCount?: number;
  readonly restSeconds?: number;
  readonly source?: SettingSource;
  /** ISO 8601. */
  readonly changedAt?: string;
}

/** Eine Geräteeinstellung wie „Sitz“ = „5“ (FA-SET-EX-02). */
export interface EquipmentEntry {
  readonly name: string;
  readonly value: string;
}

/** Geräteeinstellungen einer Übung im Gym (`UserEquipmentSetting`); `gymId` leer = „ohne Gym“ (#86). */
export interface EquipmentSetting {
  readonly id: string;
  readonly exerciseId: string;
  readonly gymId: string | null;
  readonly entries: readonly EquipmentEntry[];
  /** Zuletzt genutztes Gerät dieser Übung im Gym (#87); nur mit Gym. */
  readonly gymEquipmentId?: string | null;
  readonly changedAt?: string;
}

/** ID der Übungseinstellung, auf jedem Gerät gleich (`ExerciseSettingIds.exerciseSetting`). */
export function exerciseSettingId(ownerId: string, exerciseId: string): Promise<string> {
  return derivedId(`gymprint/exercise-setting/${ownerId}/${exerciseId}`);
}

/** ID der Geräteeinstellungen; `gymId` leer heißt „ohne Gym“ (`ExerciseSettingIds.equipmentSetting`). */
export function equipmentSettingId(
  ownerId: string,
  exerciseId: string,
  gymId: string | null = null,
): Promise<string> {
  return derivedId(`gymprint/equipment-setting/${ownerId}/${exerciseId}/${gymId ?? 'none'}`);
}

/** UUID Version 8 aus den ersten 16 Bytes von SHA-256 (ADR 0044). */
export async function derivedId(name: string): Promise<string> {
  const digest = new Uint8Array(
    await crypto.subtle.digest('SHA-256', new TextEncoder().encode(name)),
  ).slice(0, 16);
  digest[6] = (digest[6]! & 0x0f) | 0x80;
  digest[8] = (digest[8]! & 0x3f) | 0x80;
  const hex = Array.from(digest, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export function toExerciseSetting(record: LocalRecord): ExerciseSetting {
  const type = record['trackingType'] as string | null | undefined;
  return compact({
    id: record.id,
    exerciseId: String(record['exerciseId'] ?? ''),
    trackingType: isTrackingType(type ?? undefined) ? (type as TrackingType) : undefined,
    params: readParams(record['params']),
    setCount: positive(record['setCount']),
    restSeconds: typeof record['restSeconds'] === 'number' ? record['restSeconds'] : undefined,
    source: record['source'] as SettingSource | undefined,
    changedAt: (record['changedAt'] as string | null | undefined) ?? undefined,
  });
}

export function toEquipmentSetting(record: LocalRecord): EquipmentSetting {
  const entries = Array.isArray(record['entries']) ? (record['entries'] as unknown[]) : [];
  return {
    ...compact({
      id: record.id,
      exerciseId: String(record['exerciseId'] ?? ''),
      entries: entries.filter(isEntry),
      changedAt: (record['changedAt'] as string | null | undefined) ?? undefined,
    }),
    gymId: (record['gymId'] as string | null | undefined) ?? null,
    gymEquipmentId: (record['gymEquipmentId'] as string | null | undefined) ?? null,
  };
}

function isEntry(value: unknown): value is EquipmentEntry {
  const entry = value as Partial<EquipmentEntry> | null;
  return typeof entry?.name === 'string' && typeof entry.value === 'string';
}

function readParams(value: unknown): SettingParams | undefined {
  if (!value || typeof value !== 'object') return undefined;
  const params = value as Record<string, unknown>;
  const number = (key: string) => (typeof params[key] === 'number' ? params[key] : undefined);
  const mode = params['timerMode'];
  const result = compact<SettingParams>({
    unilateral: typeof params['unilateral'] === 'boolean' ? params['unilateral'] : undefined,
    intervalWork: number('intervalWork'),
    intervalRest: number('intervalRest'),
    intervalRounds: number('intervalRounds'),
    restIntensity: number('restIntensity'),
    timerMode: mode === 'countdown' || mode === 'stopwatch' ? mode : undefined,
  });
  return Object.keys(result).length > 0 ? result : undefined;
}

function positive(value: unknown): number | undefined {
  return typeof value === 'number' && value > 0 ? value : undefined;
}

/** Ob eine Übungseinstellung etwas festlegt. */
export function hasSetting(setting: ExerciseSetting | undefined): boolean {
  return (
    !!setting &&
    (setting.trackingType !== undefined ||
      setting.params !== undefined ||
      setting.setCount !== undefined ||
      setting.restSeconds !== undefined)
  );
}

/** Eine Planübung, wie sie im Training gilt (FA-SET-EX-05, FR-26, ADR 0044). */
export interface ResolvedExercise {
  readonly trackingType: TrackingType;
  readonly params?: Readonly<Record<string, number | string | boolean>>;
  readonly sets: readonly SetTemplate[];
  readonly timerMode?: TimerMode;
}

/**
 * Vorrang nach FA-SET-EX-05 und FR-26 (ADR 0044), als reine Funktion:
 *
 * - Erfassungsart: aus dem Plan, sonst aus der Übungseinstellung, sonst die Standardart der Übung.
 * - Zielwerte (Gewicht, Wiederholungen, Dauer, Distanz), Satzanzahl und Pause: aus dem Plan. Satzanzahl und Pause der
 *   Einstellung gelten nur für eine Planübung ohne Sätze (und beim Hinzufügen zu einem Plan, `newPlanSets`).
 * - Parameter der Erfassungsart (Werte je Seite, Arbeits- und Pausenzeit und Runden eines Intervalls, Intensität der
 *   Pausenphase, Countdown oder Stoppuhr): aus der Übungseinstellung, wenn sie für dieselbe Art gilt; sonst aus dem
 *   Plan. Der Plan hat für sie keinen leeren Wert, deshalb gilt die zuletzt gewählte Einstellung der Person.
 */
export function resolveExercise(
  item: PlanExercise,
  setting: ExerciseSetting | undefined,
  libraryDefault?: string,
): ResolvedExercise {
  const planType = trackingTypeOf(item, libraryDefault);
  const type =
    !isTrackingType(item.trackingType) && setting?.trackingType ? setting.trackingType : planType;
  const spec = TRACKING_SPECS[type];
  let sets: readonly SetTemplate[] = type === planType ? item.sets : convertSets(item.sets, type);
  if (sets.length === 0 && setting?.setCount)
    sets = newPlanSets(type, setting).map((set) => shapeSet(set, type));
  const params = setting?.trackingType === type ? setting.params : undefined;
  let planParams = item.params;
  if (params) {
    if (spec.sides && params.unilateral !== undefined && params.unilateral !== isUnilateral(sets))
      sets = withSides(sets, params.unilateral);
    if (type === 'interval')
      sets = sets.map((set) =>
        compact({
          ...set,
          durationSeconds: params.intervalWork ?? set.durationSeconds,
          restSeconds: params.intervalRest ?? set.restSeconds,
          rounds: params.intervalRounds ?? set.rounds,
        }),
      );
    if (spec.phaseIntensity && params.restIntensity !== undefined)
      planParams = { ...planParams, [REST_INTENSITY_PARAM]: params.restIntensity };
  }
  return compact({
    trackingType: type,
    params: planParams && Object.keys(planParams).length > 0 ? planParams : undefined,
    sets,
    timerMode: type === 'hold_time' ? params?.timerMode : undefined,
  });
}

/** Sätze einer neuen Planübung: Satzanzahl und Pause aus der Übungseinstellung (FA-SET-EX-01), sonst drei. */
export function newPlanSets(
  type: TrackingType,
  setting: ExerciseSetting | undefined,
  fallbackCount = 3,
): SetTemplate[] {
  const count = Math.min(setting?.setCount ?? fallbackCount, SETTING_LIMITS.setCount);
  const rest =
    // Beim Intervall ist `restSeconds` die Pausenphase, nicht die Pause zwischen Sätzen
    setting?.restSeconds !== undefined &&
    type !== 'interval' &&
    TRACKING_SPECS[type].fields.includes('restSeconds')
      ? { restSeconds: setting.restSeconds }
      : {};
  return Array.from({ length: count }, () => shapeSet(rest, type));
}

/** „Sitz 4 · Polster 2“. */
export function equipmentText(entries: readonly EquipmentEntry[]): string {
  return entries.map((entry) => `${entry.name} ${entry.value}`).join(' · ');
}

/** Einträge, die neu sind oder einen anderen Wert haben als `base` (für „geändert“). */
export function changedEntries(
  base: readonly EquipmentEntry[] | undefined,
  current: readonly EquipmentEntry[] | undefined,
): Set<string> {
  const before = new Map((base ?? []).map((entry) => [entry.name.toLowerCase(), entry.value]));
  return new Set(
    (current ?? [])
      .filter((entry) => before.get(entry.name.toLowerCase()) !== entry.value)
      .map((entry) => entry.name),
  );
}

/** Gleiche Liste (Reihenfolge zählt, wie sie gespeichert wird). */
export function sameEntries(
  a: readonly EquipmentEntry[] | undefined,
  b: readonly EquipmentEntry[] | undefined,
): boolean {
  const left = a ?? [];
  const right = b ?? [];
  return (
    left.length === right.length &&
    left.every((entry, i) => entry.name === right[i]!.name && entry.value === right[i]!.value)
  );
}

/** Bereinigt Einträge wie der Server: gekürzt, ohne leere, Namen eindeutig (erster gewinnt). */
export function cleanEntries(entries: readonly EquipmentEntry[]): EquipmentEntry[] {
  const seen = new Set<string>();
  const result: EquipmentEntry[] = [];
  for (const entry of entries) {
    const name = entry.name.trim().slice(0, SETTING_LIMITS.entryText);
    const value = entry.value.trim().slice(0, SETTING_LIMITS.entryText);
    if (!name || !value || seen.has(name.toLowerCase())) continue;
    seen.add(name.toLowerCase());
    result.push({ name, value });
  }
  return result.slice(0, SETTING_LIMITS.entries);
}

function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
