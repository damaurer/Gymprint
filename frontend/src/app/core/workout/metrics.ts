import type { PlanGroupType, SetSide } from '../plans/plan';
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
 * - Einseitig zählt ein Paar aus linker und rechter Seite als ein Satz (FA-TYPE-07).
 * - Bestes Set (FR-05) je Art: Gewicht (Körpergewicht: Zusatzgewicht), bei Unterstützung die geringste Unterstützung
 *   (FA-TYPE-09); geschätztes Maximum nach Epley bis 12 Wiederholungen (FR-30, E-38).
 * - Bestleistungen (FA-RES-04) je Übung und Art höchstens eine, nur gegenüber einem früheren Wert; schwerstes Gewicht
 *   und geringste Unterstützung je Wiederholungszahl (gegen alles früher mit mindestens so vielen Wiederholungen),
 *   schnellstes Tempo je Distanz in ganzen Metern (gegen alles früher über mindestens diese Distanz, #69); beim Tempo
 *   ist weniger besser. Der Zusatz (Wiederholungen bzw. Distanz) steht in `reps`.
 * - Übersicht je Übung (#68, #69) ohne Aufwärmsätze: Sätze, Wiederholungen gesamt, Volumen, bestes Set,
 *   Seitenvergleich; längste Haltezeit, Runden gesamt, Tempo über alle Sätze, Gesamtstrecke mit Last.
 * - Runden-Formate (#70, ADR 0043): Planerfüllung bei AMRAP je abgeschlossener Runde (erfüllt, wenn jede Übung der
 *   Gruppe ihr Ziel je Runde erreicht; mindestens eine Runde geplant), bei EMOM je Minute (der Satz der Minute gegen
 *   den Zielsatz dieser Minute). „Runden je Zeitfenster“ (`groupSummaries`): abgeschlossene Runden plus Wiederholungen
 *   der angefangenen Runde bzw. erfasste Minuten. Bestleistung „meiste Runden“ im AMRAP (`amrap_rounds`) je
 *   Zeitfenster (Sekunden in `reps`, nur gleich lange Zeitfenster), an der ersten Übung der Gruppe.
 */

/** Ausführungszeit eines Satzes ohne Zeitangaben (FR-28, wie `WorkoutMetrics.SECONDS_PER_SET`). */
export const METRICS_SECONDS_PER_SET = 45;
export const MAX_REPS_ESTIMATE = 12;

export type ExerciseStatus = 'replaced' | 'skipped';

export const RECORD_KINDS = [
  'heaviest_weight',
  'estimated_max',
  'least_assistance',
  'most_reps',
  'longest_hold',
  'longest_distance',
  'fastest_pace',
  'most_rounds',
  'amrap_rounds',
] as const;
export type RecordKind = (typeof RECORD_KINDS)[number];

export const RECORD_UNITS: Readonly<Record<RecordKind, string>> = {
  heaviest_weight: 'kg',
  estimated_max: 'kg',
  least_assistance: 'kg',
  most_reps: 'reps',
  longest_hold: 's',
  longest_distance: 'm',
  fastest_pace: 's_per_km',
  most_rounds: 'rounds',
  amrap_rounds: 'rounds',
};

const LOWER_IS_BETTER: ReadonlySet<RecordKind> = new Set(['fastest_pace', 'least_assistance']);

/**
 * Arten mit Zusatz in `reps`: schwerstes Gewicht und geringste Unterstützung je Wiederholungszahl, schnellstes Tempo
 * je Distanz in ganzen Metern. Sie gelten gegen alles früher mit mindestens so vielen Wiederholungen bzw. Metern.
 */
const QUALIFIED: ReadonlySet<RecordKind> = new Set([
  'heaviest_weight',
  'least_assistance',
  'fastest_pace',
  'amrap_rounds',
]);

/** Arten, deren Zusatz genau passen muss: meiste Runden im AMRAP nur gegen gleich lange Zeitfenster. */
const EXACT: ReadonlySet<RecordKind> = new Set(['amrap_rounds']);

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
  readonly side?: SetSide | string;
  readonly startedAt?: string;
  readonly completedAt?: string;
  /** Runde bzw. Minute in einer Gruppe (1-basiert, #70). */
  readonly round?: number;
  /** AMRAP: Satz der angefangenen Runde am Ende des Zeitfensters. */
  readonly partial?: boolean;
}

/**
 * Gruppe einer Übung (#70): `id` eindeutig je Einheit (in früheren Einheiten zusammen mit der Einheit), dazu Art und
 * Zeitfenster bzw. Minuten.
 */
export interface MetricsGroup {
  readonly id: string;
  readonly type: PlanGroupType | string;
  readonly timeCapSeconds?: number;
  readonly minutes?: number;
}

/** Übung einer Einheit; `key` ist die Übungs-ID. */
export interface MetricsExercise {
  readonly key: string;
  readonly trackingType: TrackingType;
  readonly status?: ExerciseStatus | string;
  readonly targets?: readonly MetricsTarget[];
  readonly sets: readonly MetricsSet[];
  readonly group?: MetricsGroup;
}

/** „Runden je Zeitfenster“ einer AMRAP- bzw. EMOM-Gruppe (#70). */
export interface GroupSummary {
  readonly id: string;
  readonly type: string;
  /** AMRAP: abgeschlossene Runden; EMOM: erfasste Minuten. */
  readonly rounds: number;
  /** AMRAP: Wiederholungen der angefangenen Runde; EMOM 0. */
  readonly partialReps: number;
  /** AMRAP: Zeitfenster in Sekunden; EMOM: Minuten × 60. */
  readonly seconds: number;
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

/** Wiederholungen und Zeit einer Seite im Seitenvergleich. */
export interface SideTotals {
  readonly reps: number;
  readonly durationSeconds: number;
}

/**
 * Übersicht einer Übung der Einheit (#68, #69) ohne Aufwärmsätze; `repsTotal` nur bei Arten mit Wiederholungen,
 * `volumeKg` nur bei Wiederholungen mit Gewicht, Seiten nur bei Sätzen mit Seite. Je Zeitart: `longestSeconds` die
 * längste Haltezeit (Halten), `roundsTotal` die Runden (Intervall), `paceSecondsPerKm` das Tempo über alle Sätze mit
 * Dauer und Distanz (Ausdauer), `loadDistanceMeters` die Strecke der Sätze mit Gewicht (Gewicht und Strecke).
 */
export interface ExerciseSummary {
  readonly setCount: number;
  readonly warmupCount: number;
  readonly repsTotal: number | null;
  readonly volumeKg: number | null;
  readonly workSeconds: number;
  readonly distanceMeters: number;
  readonly bestSetId: string | null;
  readonly sides: { readonly left: SideTotals; readonly right: SideTotals } | null;
  readonly longestSeconds: number | null;
  readonly roundsTotal: number | null;
  readonly paceSecondsPerKm: number | null;
  readonly loadDistanceMeters: number | null;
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
    let before: MetricsSet | undefined;
    for (const set of exercise.sets) {
      if (!secondSide(before, set)) setCount++;
      before = set;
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

/** Rechte Seite direkt nach der linken: Beide zusammen sind ein Satz (FA-TYPE-07). */
export function secondSide(before: MetricsSet | undefined, set: MetricsSet): boolean {
  return set.side === 'right' && before?.side === 'left';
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
  const groups = groupsOf(exercises);
  for (const group of groups.values()) {
    if (!isRoundAmrap(group)) continue;
    const rounds = completedRounds(group.members);
    planned += Math.max(rounds.length, 1);
    for (const round of rounds)
      if (
        group.members.every((member) => {
          const set = member.sets.find(
            (item) => !isWarmup(item) && !item.partial && item.round === round,
          );
          return (
            set !== undefined && fulfilled(member.trackingType, member.targets?.[0] ?? {}, set) > 0
          );
        })
      )
        done++;
  }
  for (const exercise of exercises) {
    const group = exercise.group ? groups.get(exercise.group.id) : undefined;
    if (group && isRoundAmrap(group)) continue;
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
    if (group?.type === 'emom' && normal.every((set) => set.round !== undefined)) {
      // Je Minute: Minute m der Gruppe mit n Übungen ist die ⌊(m − 1) / n⌋-te Minute dieser Übung; einseitig hat jede
      // Minute ein Zielpaar links/rechts
      const size = group.members.length;
      const seen = new Set<number>();
      for (const set of normal) {
        const minute = Math.floor((set.round! - 1) / size);
        const index = set.side ? minute * 2 + (set.side === 'right' ? 1 : 0) : minute;
        if (index < 0 || index >= targets.length || seen.has(index)) continue;
        seen.add(index);
        done += fulfilled(exercise.trackingType, targets[index]!, set);
      }
      continue;
    }
    for (let i = 0; i < targets.length && i < normal.length; i++)
      done += fulfilled(exercise.trackingType, targets[i]!, normal[i]!);
  }
  if (planned === 0) return null;
  return Math.floor((200 * done + planned) / (2 * planned));
}

interface GroupMembers {
  readonly id: string;
  readonly type: string;
  readonly timeCapSeconds: number;
  readonly minutes: number;
  readonly members: MetricsExercise[];
}

/** Übungen je Gruppe in ihrer Reihenfolge. */
function groupsOf(exercises: readonly MetricsExercise[]): Map<string, GroupMembers> {
  const result = new Map<string, GroupMembers>();
  for (const exercise of exercises) {
    const group = exercise.group;
    if (!group) continue;
    let entry = result.get(group.id);
    if (!entry)
      result.set(
        group.id,
        (entry = {
          id: group.id,
          type: group.type,
          timeCapSeconds: group.timeCapSeconds ?? 0,
          minutes: group.minutes ?? 0,
          members: [],
        }),
      );
    entry.members.push(exercise);
  }
  return result;
}

/**
 * AMRAP mit Runden (#70): mit Zeitfenster oder erfassten Runden. Einheiten vor #70 haben beides nicht; ihre Gruppen
 * zählen wie bisher je Satz (ADR 0043).
 */
function isRoundAmrap(group: GroupMembers): boolean {
  return group.type === 'amrap' && (group.timeCapSeconds > 0 || hasRounds(group));
}

/** EMOM mit Minuten (#70); Einheiten vor #70 bekommen keine Übersicht „Runden je Zeitfenster“. */
function isRoundEmom(group: GroupMembers): boolean {
  return group.type === 'emom' && (group.minutes > 0 || hasRounds(group));
}

function hasRounds(group: GroupMembers): boolean {
  return group.members.some((member) => member.sets.some((set) => set.round !== undefined));
}

/** Abgeschlossene Runden eines AMRAP: Runden der Sätze ohne Aufwärmen und ohne angefangene Runde, aufsteigend. */
function completedRounds(members: readonly MetricsExercise[]): number[] {
  const rounds = new Set<number>();
  for (const member of members)
    for (const set of member.sets)
      if (!isWarmup(set) && !set.partial && set.round !== undefined && set.round > 0)
        rounds.add(set.round);
  return [...rounds].sort((a, b) => a - b);
}

/** „Runden je Zeitfenster“ der AMRAP- und EMOM-Gruppen in der Reihenfolge ihrer ersten Übung (#70). */
export function groupSummaries(exercises: readonly MetricsExercise[]): GroupSummary[] {
  const result: GroupSummary[] = [];
  for (const group of groupsOf(exercises).values()) {
    if (isRoundAmrap(group)) {
      let partialReps = 0;
      for (const member of group.members)
        for (const set of member.sets)
          if (!isWarmup(set) && set.partial) partialReps += set.reps ?? 0;
      result.push({
        id: group.id,
        type: group.type,
        rounds: completedRounds(group.members).length,
        partialReps,
        seconds: group.timeCapSeconds,
      });
    } else if (isRoundEmom(group)) {
      const minutes = new Set<number>();
      for (const member of group.members)
        for (const set of member.sets)
          if (!isWarmup(set) && set.round !== undefined && set.round > 0) minutes.add(set.round);
      result.push({
        id: group.id,
        type: group.type,
        rounds: minutes.size,
        partialReps: 0,
        seconds: group.minutes * 60,
      });
    }
  }
  return result;
}

/**
 * Bestleistungskandidaten der AMRAP-Gruppen (#70): je Gruppe „meiste Runden“ an ihrer ersten Übung, mit dem Satz
 * dieser Übung aus der letzten abgeschlossenen Runde.
 */
function groupCandidates(
  exercises: readonly MetricsExercise[],
): Map<MetricsExercise, { candidate: Candidate; setId: string }[]> {
  const result = new Map<MetricsExercise, { candidate: Candidate; setId: string }[]>();
  for (const group of groupsOf(exercises).values()) {
    if (group.type !== 'amrap' || group.timeCapSeconds <= 0) continue;
    const rounds = completedRounds(group.members);
    const last = rounds.at(-1);
    if (last === undefined) continue;
    const first = group.members[0]!;
    const set =
      group.members
        .flatMap((member) => member.sets)
        .find((item) => !isWarmup(item) && !item.partial && item.round === last) ?? first.sets[0];
    const own = first.sets.find((item) => !isWarmup(item) && !item.partial && item.round === last);
    result.set(first, [
      {
        candidate: { kind: 'amrap_rounds', reps: group.timeCapSeconds, value: rounds.length },
        setId: (own ?? set)!.id,
      },
    ]);
  }
  return result;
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

/**
 * Bestes Set (FR-05) ohne Aufwärmsätze je Erfassungsart: Körpergewicht nach Zusatzgewicht (fehlend 0), Unterstützung
 * nach geringster Unterstützung (fehlend 0), sonst nach Gewicht (nur Sätze mit Gewicht); bei Gleichstand mehr
 * Wiederholungen. `null`, wenn kein Satz zählt.
 */
export function bestSet<T extends MetricsSet>(
  sets: readonly T[],
  type: TrackingType = 'reps_weight',
): T | null {
  const bodyweight = type === 'reps_bodyweight' || type === 'reps_assisted';
  let best: T | null = null;
  for (const set of sets) {
    if (isWarmup(set) || (!bodyweight && set.weightKg === undefined)) continue;
    if (!best) {
      best = set;
      continue;
    }
    let compared = tenths(set.weightKg ?? 0) - tenths(best.weightKg ?? 0);
    if (type === 'reps_assisted') compared = -compared;
    if (compared > 0 || (compared === 0 && (set.reps ?? 0) > (best.reps ?? 0))) best = set;
  }
  return best;
}

/** Übersicht einer Übung der Einheit (#68). */
export function exerciseSummary(type: TrackingType, sets: readonly MetricsSet[]): ExerciseSummary {
  let setCount = 0;
  let warmupCount = 0;
  let reps = 0;
  let anyReps = false;
  let volumeTenths = 0;
  let work = 0;
  let distanceTenths = 0;
  let sided = false;
  let longest = 0;
  let roundsTotal = 0;
  let paceSeconds = 0;
  let paceTenths = 0;
  let loadTenths = 0;
  const left = { reps: 0, durationSeconds: 0 };
  const right = { reps: 0, durationSeconds: 0 };
  let before: MetricsSet | undefined;
  for (const set of sets) {
    if (isWarmup(set)) {
      warmupCount++;
      continue;
    }
    if (!secondSide(before, set)) setCount++;
    before = set;
    if (set.reps !== undefined) {
      reps += set.reps;
      anyReps = true;
    }
    if (type === 'reps_weight' && set.weightKg !== undefined && set.reps !== undefined)
      volumeTenths += tenths(set.weightKg) * set.reps;
    work += workSeconds(type, set);
    if (set.distanceMeters !== undefined) distanceTenths += tenths(set.distanceMeters);
    longest = Math.max(longest, set.durationSeconds ?? 0);
    roundsTotal += set.rounds ?? 0;
    if (
      set.durationSeconds !== undefined &&
      set.durationSeconds > 0 &&
      set.distanceMeters !== undefined &&
      set.distanceMeters > 0
    ) {
      paceSeconds += set.durationSeconds;
      paceTenths += tenths(set.distanceMeters);
    }
    if (set.weightKg !== undefined && set.weightKg > 0 && set.distanceMeters !== undefined)
      loadTenths += tenths(set.distanceMeters);
    if (set.side === 'left' || set.side === 'right') {
      sided = true;
      const side = set.side === 'left' ? left : right;
      side.reps += set.reps ?? 0;
      side.durationSeconds += set.durationSeconds ?? 0;
    }
  }
  const withReps = type === 'reps_weight' || type === 'reps_bodyweight' || type === 'reps_assisted';
  return {
    setCount,
    warmupCount,
    repsTotal: withReps || anyReps ? reps : null,
    volumeKg: type === 'reps_weight' ? volumeTenths / 10 : null,
    workSeconds: work,
    distanceMeters: distanceTenths / 10,
    bestSetId: bestSet(sets, type)?.id ?? null,
    sides: sided ? { left, right } : null,
    longestSeconds: type === 'hold_time' ? longest : null,
    roundsTotal: type === 'interval' ? roundsTotal : null,
    paceSecondsPerKm: type === 'endurance' ? pace(paceSeconds, paceTenths / 10) : null,
    loadDistanceMeters: type === 'weight_distance' ? loadTenths / 10 : null,
  };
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
      if (set.reps !== undefined && set.reps > 0) {
        if (set.weightKg !== undefined && set.weightKg > 0)
          result.push({
            kind: 'heaviest_weight',
            reps: set.reps,
            value: tenths(set.weightKg) / 10,
          });
        result.push({ kind: 'most_reps', value: set.reps });
      }
      break;
    case 'reps_assisted':
      // Fortschritt heißt weniger Unterstützung (FA-TYPE-09), je Wiederholungszahl; ohne Gewicht keine
      if (set.reps !== undefined && set.reps > 0)
        result.push({
          kind: 'least_assistance',
          reps: set.reps,
          value: tenths(set.weightKg ?? 0) / 10,
        });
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
      // Tempo je Distanz (#69): ein Sprint über 400 m schlägt nicht das Tempo eines 10-km-Laufs
      const speed = type === 'endurance' ? pace(set.durationSeconds, set.distanceMeters) : null;
      if (speed !== null)
        result.push({
          kind: 'fastest_pace',
          reps: Math.floor(tenths(set.distanceMeters!) / 10),
          value: speed,
        });
      break;
    }
    default:
    // Keine weiteren Arten
  }
  return result;
}

/**
 * Frühere Bestwerte einer Übung und Erfassungsart: je Art ein Wert; schwerstes Gewicht und geringste Unterstützung je
 * Wiederholungszahl, schnellstes Tempo je Distanz (`QUALIFIED`).
 */
export class Bests {
  private readonly values = new Map<RecordKind, number>();
  private readonly qualified = new Map<RecordKind, Map<number, number>>();

  add(candidate: Candidate): void {
    if (QUALIFIED.has(candidate.kind)) {
      let byQualifier = this.qualified.get(candidate.kind);
      if (!byQualifier) this.qualified.set(candidate.kind, (byQualifier = new Map()));
      const qualifier = candidate.reps ?? 0;
      const current = byQualifier.get(qualifier);
      if (current === undefined || better(candidate.kind, candidate.value, current))
        byQualifier.set(qualifier, candidate.value);
      return;
    }
    const current = this.values.get(candidate.kind);
    if (current === undefined || better(candidate.kind, candidate.value, current))
      this.values.set(candidate.kind, candidate.value);
  }

  /** Bester früherer Wert der Art mit mindestens so vielen Wiederholungen bzw. Metern (`EXACT`: genau so vielen). */
  atLeast(kind: RecordKind, qualifier: number): number | undefined {
    if (EXACT.has(kind)) return this.qualified.get(kind)?.get(qualifier);
    let best: number | undefined;
    for (const [count, value] of this.qualified.get(kind) ?? [])
      if (count >= qualifier && (best === undefined || better(kind, value, best))) best = value;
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
  for (const [exercise, found] of groupCandidates(previous)) {
    const key = bestsKey(exercise.key, exercise.trackingType);
    let entry = result.get(key);
    if (!entry) result.set(key, (entry = new Bests()));
    for (const { candidate } of found) entry.add(candidate);
  }
  return result;
}

/** Neue Bestleistungen einer Einheit gegenüber früheren Bestwerten, in der Reihenfolge der Übungen und Arten. */
export function personalRecords(
  exercises: readonly MetricsExercise[],
  previous: ReadonlyMap<string, Bests>,
): PersonalRecord[] {
  const grouped = new Map<string, MetricsExercise[]>();
  const fromGroups = groupCandidates(exercises);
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
      for (const { candidate, setId } of [
        ...exercise.sets.flatMap((set) =>
          candidates(exercise.trackingType, set).map((candidate) => ({ candidate, setId: set.id })),
        ),
        ...(fromGroups.get(exercise) ?? []),
      ]) {
        if (!beats(candidate, before)) continue;
        const current = best.get(candidate.kind);
        if (!current || improves(candidate, current))
          best.set(candidate.kind, {
            key: group[0]!.key,
            setId,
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

/** Bisheriger Bestwert, den eine Bestleistung übertrifft (wie `WorkoutMetrics.previousValue` auf dem Server). */
export function previousBest(
  record: PersonalRecord,
  before: Bests | undefined,
): number | undefined {
  if (!before) return undefined;
  return QUALIFIED.has(record.kind)
    ? before.atLeast(record.kind, record.reps ?? 0)
    : before.get(record.kind);
}

function beats(candidate: Candidate, before: Bests): boolean {
  if (QUALIFIED.has(candidate.kind)) {
    const value = before.atLeast(candidate.kind, candidate.reps ?? 0);
    return value !== undefined && better(candidate.kind, candidate.value, value);
  }
  const value = before.get(candidate.kind);
  return value !== undefined && better(candidate.kind, candidate.value, value);
}

function improves(candidate: Candidate, current: PersonalRecord): boolean {
  if (better(candidate.kind, candidate.value, current.value)) return true;
  return (
    QUALIFIED.has(candidate.kind) &&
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
