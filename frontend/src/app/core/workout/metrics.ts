import type { TrackingType } from '../plans/set-fields';
import type { SetType } from './workout';

/**
 * Rechenregeln für Kennzahlen und Bestleistungen einer Einheit (#67, docs/02 §3.7.15), offline im Gerät. Muss
 * `WorkoutMetrics` auf dem Server entsprechen; beide prüfen `docs/formate/kennzahlen-fixtures.json`. Nach dem
 * Abgleich gelten die Werte des Servers.
 *
 * Gerechnet wird in ganzen Zehnteln (Gewicht in 0,1 kg, Distanz in 0,1 m) und mit ganzzahligen Divisionen, damit
 * Gleitkomma nie anders rundet als `BigDecimal` auf dem Server; gerundet wird kaufmännisch.
 *
 * - Aktive Zeit je Satz (FR-28): Start bis Abschluss, sonst die Dauer (Intervall: Dauer je Runde mal Runden), sonst
 *   45 s; insgesamt höchstens die Gesamtdauer. Pause = Dauer minus aktive Zeit.
 * - Volumen nur bei Wiederholungen mit Gewicht ohne Aufwärmsätze (FR-25); Arbeitszeit bei Halten, Intervall,
 *   Ausdauer, Gewicht und Strecke; Distanz aller Sätze.
 * - Planerfüllung (FR-29): normale Sätze in Reihenfolge gegen die Zielsätze, erfüllt ab 90 % der Zielwiederholungen
 *   bzw. Zielzeit (und Zieldistanz), beim Intervall je Runde; ersetzte Übungen erfüllt, übersprungene nicht.
 * - Bestes Set (FR-05), geschätztes Maximum nach Epley bis 12 Wiederholungen (FR-30, E-38).
 * - Bestleistungen (FA-RES-04) je Übung und Art höchstens eine, nur gegenüber einem früheren Wert; schwerstes Gewicht
 *   je Wiederholungszahl (schwerer als alles früher mit mindestens so vielen Wiederholungen), Tempo: weniger ist besser.
 */

/** Ausführungszeit eines Satzes ohne Zeitangaben (FR-28, wie `WorkoutMetrics.SECONDS_PER_SET`). */
export const METRICS_SECONDS_PER_SET = 45;
export const MAX_REPS_ESTIMATE = 12;

export type ExerciseStatus = 'replaced' | 'skipped';

export const RECORD_KINDS = [
  'heaviest_weight',
  'estimated_max',
  'most_reps',
  'longest_hold',
  'longest_distance',
  'fastest_pace',
  'most_rounds',
] as const;
export type RecordKind = (typeof RECORD_KINDS)[number];

export const RECORD_UNITS: Readonly<Record<RecordKind, string>> = {
  heaviest_weight: 'kg',
  estimated_max: 'kg',
  most_reps: 'reps',
  longest_hold: 's',
  longest_distance: 'm',
  fastest_pace: 's_per_km',
  most_rounds: 'rounds',
};

const LOWER_IS_BETTER: ReadonlySet<RecordKind> = new Set(['fastest_pace']);

export interface MetricsTarget {
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
}

export interface MetricsSet {
  readonly id: string;
  readonly setType?: SetType | string;
  readonly weightKg?: number;
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
  readonly startedAt?: string;
  readonly completedAt?: string;
}

/** Übung einer Einheit; `key` ist die Übungs-ID. */
export interface MetricsExercise {
  readonly key: string;
  readonly trackingType: TrackingType;
  readonly status?: ExerciseStatus | string;
  readonly targets?: readonly MetricsTarget[];
  readonly sets: readonly MetricsSet[];
}

export interface MetricsTotals {
  readonly durationSeconds: number;
  readonly activeSeconds: number;
  readonly pauseSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly workSeconds: number;
  readonly distanceMeters: number;
  readonly planFulfillmentPercent: number | null;
}

export interface Candidate {
  readonly kind: RecordKind;
  readonly reps?: number;
  readonly value: number;
}

export interface PersonalRecord {
  readonly key: string;
  readonly setId: string;
  readonly kind: RecordKind;
  readonly reps?: number;
  readonly value: number;
}

// --- Kennzahlen ---

export function totals(
  startedAt: string,
  endedAt: string,
  exercises: readonly MetricsExercise[],
): MetricsTotals {
  const durationSeconds = Math.max(
    0,
    Math.floor((Date.parse(endedAt) - Date.parse(startedAt)) / 1000),
  );
  let active = 0;
  let setCount = 0;
  let volumeTenths = 0;
  let work = 0;
  let distanceTenths = 0;
  for (const exercise of exercises) {
    for (const set of exercise.sets) {
      setCount++;
      active += activeSeconds(exercise.trackingType, set);
      if (
        exercise.trackingType === 'reps_weight' &&
        !isWarmup(set) &&
        set.weightKg !== undefined &&
        set.reps !== undefined
      )
        volumeTenths += tenths(set.weightKg) * set.reps;
      work += workSeconds(exercise.trackingType, set);
      if (set.distanceMeters !== undefined) distanceTenths += tenths(set.distanceMeters);
    }
  }
  const activeTotal = Math.min(active, durationSeconds);
  return {
    durationSeconds,
    activeSeconds: activeTotal,
    pauseSeconds: durationSeconds - activeTotal,
    setCount,
    volumeKg: volumeTenths / 10,
    workSeconds: work,
    distanceMeters: distanceTenths / 10,
    planFulfillmentPercent: planFulfillment(exercises),
  };
}

export function activeSeconds(type: TrackingType, set: MetricsSet): number {
  if (set.startedAt && set.completedAt)
    return Math.max(
      0,
      Math.floor((Date.parse(set.completedAt) - Date.parse(set.startedAt)) / 1000),
    );
  return set.durationSeconds !== undefined ? workSeconds(type, set) : METRICS_SECONDS_PER_SET;
}

export function workSeconds(type: TrackingType, set: MetricsSet): number {
  if (set.durationSeconds === undefined) return 0;
  switch (type) {
    case 'interval':
      return set.durationSeconds * rounds(set.rounds);
    case 'hold_time':
    case 'endurance':
    case 'weight_distance':
      return set.durationSeconds;
    default:
      return 0;
  }
}

// --- Planerfüllung (FR-29) ---

export function planFulfillment(exercises: readonly MetricsExercise[]): number | null {
  let planned = 0;
  let done = 0;
  for (const exercise of exercises) {
    const targets = exercise.targets ?? [];
    const interval = exercise.trackingType === 'interval';
    let exercisePlanned = 0;
    for (const target of targets) exercisePlanned += interval ? rounds(target.rounds) : 1;
    planned += exercisePlanned;
    if (exercise.status === 'skipped') continue;
    if (exercise.status === 'replaced') {
      done += exercisePlanned;
      continue;
    }
    const normal = exercise.sets.filter((set) => !isWarmup(set));
    for (let i = 0; i < targets.length && i < normal.length; i++)
      done += fulfilled(exercise.trackingType, targets[i]!, normal[i]!);
  }
  if (planned === 0) return null;
  return Math.floor((200 * done + planned) / (2 * planned));
}

function fulfilled(type: TrackingType, target: MetricsTarget, set: MetricsSet): number {
  if (type === 'interval') {
    if (!reaches(set.durationSeconds, target.durationSeconds)) return 0;
    return Math.min(rounds(set.rounds), rounds(target.rounds));
  }
  let reached: boolean;
  switch (type) {
    case 'reps_weight':
    case 'reps_bodyweight':
    case 'reps_assisted':
      reached = reaches(set.reps, target.reps);
      break;
    case 'hold_time':
      reached = reaches(set.durationSeconds, target.durationSeconds);
      break;
    default:
      reached =
        reaches(set.durationSeconds, target.durationSeconds) &&
        reachesTenths(set.distanceMeters, target.distanceMeters);
  }
  return reached ? 1 : 0;
}

function reaches(value: number | undefined, target: number | undefined): boolean {
  if (target === undefined || target <= 0) return true;
  return value !== undefined && 10 * value >= 9 * target;
}

function reachesTenths(value: number | undefined, target: number | undefined): boolean {
  if (target === undefined || target <= 0) return true;
  return value !== undefined && 10 * tenths(value) >= 9 * tenths(target);
}

function rounds(value: number | undefined): number {
  return value === undefined ? 1 : Math.max(value, 0);
}

// --- Bestes Set, geschätztes Maximum, Tempo ---

/** Bestes Set (FR-05) ohne Aufwärmsätze; `null` ohne Satz mit Gewicht. */
export function bestSet<T extends MetricsSet>(sets: readonly T[]): T | null {
  let best: T | null = null;
  for (const set of sets) {
    if (isWarmup(set) || set.weightKg === undefined) continue;
    if (
      !best ||
      tenths(set.weightKg) > tenths(best.weightKg!) ||
      (tenths(set.weightKg) === tenths(best.weightKg!) && (set.reps ?? 0) > (best.reps ?? 0))
    )
      best = set;
  }
  return best;
}

/** Geschätztes Maximum nach Epley in kg (eine Nachkommastelle); `null` außerhalb 1 bis 12 Wiederholungen. */
export function estimatedMax(
  weightKg: number | undefined,
  reps: number | undefined,
): number | null {
  if (
    weightKg === undefined ||
    reps === undefined ||
    reps < 1 ||
    reps > MAX_REPS_ESTIMATE ||
    weightKg <= 0
  )
    return null;
  if (reps === 1) return tenths(weightKg) / 10;
  const scaled = tenths(weightKg) * (30 + reps);
  return Math.floor((2 * scaled + 30) / 60) / 10;
}

/** Tempo in ganzen Sekunden je Kilometer; `null` ohne Dauer oder Distanz. */
export function pace(
  durationSeconds: number | undefined,
  distanceMeters: number | undefined,
): number | null {
  if (!durationSeconds || durationSeconds <= 0 || !distanceMeters || distanceMeters <= 0)
    return null;
  const distance = tenths(distanceMeters);
  // Unter 0,05 m ist die Distanz in Zehnteln 0: kein Tempo statt Division durch null
  if (distance <= 0) return null;
  return Math.floor((2 * 10_000 * durationSeconds + distance) / (2 * distance));
}

// --- Bestleistungen ---

export function candidates(type: TrackingType, set: MetricsSet): Candidate[] {
  if (isWarmup(set)) return [];
  const result: Candidate[] = [];
  switch (type) {
    case 'reps_weight':
      if (
        set.weightKg !== undefined &&
        set.weightKg > 0 &&
        set.reps !== undefined &&
        set.reps > 0
      ) {
        result.push({ kind: 'heaviest_weight', reps: set.reps, value: tenths(set.weightKg) / 10 });
        const estimate = estimatedMax(set.weightKg, set.reps);
        if (estimate !== null) result.push({ kind: 'estimated_max', value: estimate });
      }
      break;
    case 'reps_bodyweight':
      if (set.reps !== undefined && set.reps > 0)
        result.push({ kind: 'most_reps', value: set.reps });
      break;
    case 'hold_time':
      if (set.durationSeconds !== undefined && set.durationSeconds > 0)
        result.push({ kind: 'longest_hold', value: set.durationSeconds });
      break;
    case 'interval':
      if (set.rounds !== undefined && set.rounds > 0)
        result.push({ kind: 'most_rounds', value: set.rounds });
      break;
    case 'endurance':
    case 'weight_distance': {
      if (set.distanceMeters !== undefined && set.distanceMeters > 0)
        result.push({ kind: 'longest_distance', value: tenths(set.distanceMeters) / 10 });
      const speed = type === 'endurance' ? pace(set.durationSeconds, set.distanceMeters) : null;
      if (speed !== null) result.push({ kind: 'fastest_pace', value: speed });
      break;
    }
    default:
    // Unterstützung: weniger ist besser, das Gewicht allein ist keine Bestleistung
  }
  return result;
}

/** Frühere Bestwerte einer Übung und Erfassungsart: je Art ein Wert, schwerstes Gewicht je Wiederholungszahl. */
export class Bests {
  private readonly values = new Map<RecordKind, number>();
  private readonly heaviestByReps = new Map<number, number>();

  add(candidate: Candidate): void {
    if (candidate.kind === 'heaviest_weight') {
      const reps = candidate.reps!;
      this.heaviestByReps.set(reps, Math.max(this.heaviestByReps.get(reps) ?? 0, candidate.value));
      return;
    }
    const current = this.values.get(candidate.kind);
    if (current === undefined || better(candidate.kind, candidate.value, current))
      this.values.set(candidate.kind, candidate.value);
  }

  heaviestAtLeast(reps: number): number | undefined {
    let best: number | undefined;
    for (const [count, weight] of this.heaviestByReps)
      if (count >= reps && (best === undefined || weight > best)) best = weight;
    return best;
  }

  get(kind: RecordKind): number | undefined {
    return this.values.get(kind);
  }
}

export function bestsKey(key: string, type: TrackingType): string {
  return `${key}/${type}`;
}

export function bests(previous: readonly MetricsExercise[]): Map<string, Bests> {
  const result = new Map<string, Bests>();
  for (const exercise of previous) {
    const key = bestsKey(exercise.key, exercise.trackingType);
    let entry = result.get(key);
    if (!entry) result.set(key, (entry = new Bests()));
    for (const set of exercise.sets)
      for (const candidate of candidates(exercise.trackingType, set)) entry.add(candidate);
  }
  return result;
}

/** Neue Bestleistungen einer Einheit gegenüber früheren Bestwerten, in der Reihenfolge der Übungen und Arten. */
export function personalRecords(
  exercises: readonly MetricsExercise[],
  previous: ReadonlyMap<string, Bests>,
): PersonalRecord[] {
  const grouped = new Map<string, MetricsExercise[]>();
  for (const exercise of exercises) {
    const key = bestsKey(exercise.key, exercise.trackingType);
    grouped.set(key, [...(grouped.get(key) ?? []), exercise]);
  }
  const result: PersonalRecord[] = [];
  for (const [key, group] of grouped) {
    const before = previous.get(key);
    if (!before) continue;
    const best = new Map<RecordKind, PersonalRecord>();
    for (const exercise of group)
      for (const set of exercise.sets)
        for (const candidate of candidates(exercise.trackingType, set)) {
          if (!beats(candidate, before)) continue;
          const current = best.get(candidate.kind);
          if (!current || improves(candidate, current))
            best.set(candidate.kind, {
              key: group[0]!.key,
              setId: set.id,
              kind: candidate.kind,
              ...(candidate.reps !== undefined ? { reps: candidate.reps } : {}),
              value: candidate.value,
            });
        }
    for (const kind of RECORD_KINDS) {
      const record = best.get(kind);
      if (record) result.push(record);
    }
  }
  return result;
}

function beats(candidate: Candidate, before: Bests): boolean {
  if (candidate.kind === 'heaviest_weight') {
    const heaviest = before.heaviestAtLeast(candidate.reps!);
    return heaviest !== undefined && candidate.value > heaviest;
  }
  const value = before.get(candidate.kind);
  return value !== undefined && better(candidate.kind, candidate.value, value);
}

function improves(candidate: Candidate, current: PersonalRecord): boolean {
  if (better(candidate.kind, candidate.value, current.value)) return true;
  return (
    candidate.kind === 'heaviest_weight' &&
    candidate.value === current.value &&
    (candidate.reps ?? 0) > (current.reps ?? 0)
  );
}

function better(kind: RecordKind, candidate: number, than: number): boolean {
  return LOWER_IS_BETTER.has(kind) ? candidate < than : candidate > than;
}

function isWarmup(set: MetricsSet): boolean {
  return set.setType === 'warmup';
}

/** Wert in ganzen Zehnteln, kaufmännisch gerundet (wie `setScale(1, HALF_UP)`). */
export function tenths(value: number): number {
  return Math.round(value * 10 + 1e-9 * Math.sign(value));
}
