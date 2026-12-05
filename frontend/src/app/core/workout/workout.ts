import type { EquipmentEntry } from '../exercises/exercise-settings';
import { normalizeKg } from '../format/weight';
import { type MetricsExercise, type MetricsGroup, type MetricsTarget, totals } from './metrics';
import type { LocalRecord } from '../offline/local-db';
import {
  type IntervalPlan,
  type SetTimer,
  type TimerMode,
  intervalPosition,
  isTimed,
  timerDueAt,
  timerElapsed,
  wholeSeconds,
} from './set-timer';
import type { IntensityUnit, PlanGroupType, SetSide, SetTemplate } from '../plans/plan';
import type { GroupParams } from '../plans/plan-groups';
import {
  REST_INTENSITY_PARAM,
  TRACKING_SPECS,
  convertSets,
  defaultValue,
  isUnilateral,
  withSides,
  type SetField,
  type TrackingType,
} from '../plans/set-fields';
import { GYM_SOURCES, type GymSource } from '../gyms/current-gym';
import { roundToStep } from '../gyms/weight-steps';

/** Namen im Sync-Protokoll und der lokalen Tabellen (`ActiveWorkoutSyncHandler`, `WorkoutSessionSyncHandler`). */
export const ACTIVE_WORKOUT_ENTITY = 'active-workout';
export const WORKOUT_SESSION_ENTITY = 'workout-session';

export type SetType = 'normal' | 'warmup' | 'drop' | 'failure';
/** Reihenfolge beim Umschalten mit einem Tippen (FA-LOG-05). */
export const SET_TYPES: readonly SetType[] = ['normal', 'warmup', 'drop', 'failure'];
/** Skala der Anstrengung (RPE, FA-LOG-04); Wiederholungen in Reserve = 10 − RPE. */
export const EFFORT_SCALE: readonly number[] = [6, 7, 7.5, 8, 8.5, 9, 9.5, 10];
/** Länge der Notiz je Satz wie `LoggedSet.MAX_NOTE` auf dem Server. */
export const MAX_SET_NOTE = 500;
export type InputMethod = 'tap' | 'voice' | 'notification';

/** Werte eines Satzes, die erfasst werden (Felder wie `LoggedSet` auf dem Server); Gewicht in kg. */
export interface SetValues {
  readonly weightKg?: number;
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
  readonly intensityValue?: number;
  /** Ausdauer (FA-TYPE-05): Steigung in Prozent, Kalorien laut Gerät, Herzfrequenz (manuell). */
  readonly inclinePercent?: number;
  readonly calories?: number;
  readonly heartRate?: number;
}

/** Felder aus `SetValues`, die die Erfassung im Training ändert. */
export type ValueField = keyof SetValues;
/** Felder, die es auch im Plan gibt (alle außer `LOG_ONLY_FIELDS`). */
export type PlanValueField = ValueField & SetField;

/**
 * Felder, die es nur bei der Erfassung gibt, nicht im Plan (FA-TYPE-05): Sie werden nur im Training eingegeben, nie
 * aus Plan, früheren Sätzen oder Standardwerten vorbelegt.
 */
export const LOG_ONLY_FIELDS: Readonly<Partial<Record<TrackingType, readonly ValueField[]>>> = {
  endurance: ['inclinePercent', 'calories', 'heartRate'],
};

/** Ein erfasster Satz im Stand des aktiven Trainings. */
export interface LoggedSet extends SetValues {
  readonly id: string;
  readonly intensityUnit?: IntensityUnit;
  readonly side?: SetSide;
  readonly setType: SetType;
  /** Anstrengung als RPE (FA-LOG-04), nur wenn in den Einstellungen eingeschaltet. */
  readonly effort?: number;
  /** Kurze Notiz (FA-LOG-04), nur wenn in den Einstellungen eingeschaltet. */
  readonly note?: string;
  readonly inputMethod: InputMethod;
  /** ISO 8601; Start des Timers bei Halten, Intervall und Ausdauer (#69), sonst leer. */
  readonly startedAt?: string;
  /** ISO 8601. */
  readonly completedAt: string;
  /** Runde (Supersatz, Zirkel, AMRAP) bzw. Minute (EMOM) in einer Gruppe, 1-basiert (#70). */
  readonly round?: number;
  /** AMRAP: Satz der angefangenen Runde am Ende des Zeitfensters (#70). */
  readonly partial?: boolean;
  /**
   * Im Training geänderte Zielwerte dieses Satzes (#71): Felder, deren Wert die Person gegenüber dem Zielsatz des Plans
   * geändert hat (nicht gemessene Werte eines Timers). Grundlage der Frage „Auch im Plan übernehmen?“; geht nicht an
   * den Server.
   */
  readonly adjusted?: readonly AdjustedField[];
}

/**
 * Grund für eine übersprungene Übung (#72, docs/04 §5.19) wie `SkipReason` auf dem Server. „Gerät defekt“ und „Nicht
 * vorhanden“ bereiten eine Gerätemeldung vor (#87).
 */
export type SkipReason =
  | 'equipment_busy'
  | 'equipment_broken'
  | 'equipment_missing'
  | 'pain'
  | 'no_time'
  | 'no_motivation'
  | 'other';
/** Reihenfolge im Sheet: die drei Gerätegründe zuerst, „Einfach überspringen“ zuletzt. */
export const SKIP_REASONS: readonly SkipReason[] = [
  'equipment_busy',
  'equipment_broken',
  'equipment_missing',
  'pain',
  'no_time',
  'no_motivation',
  'other',
];
/** Länge der Notiz zum Überspringen wie `SessionExercise.MAX_SKIP_NOTE`. */
export const MAX_SKIP_NOTE = 500;

/** Übersprungen (#72): Grund, optional Notiz, Zeitpunkt. */
export interface SkipInfo {
  readonly reason: SkipReason;
  readonly note?: string;
  /** ISO 8601. */
  readonly at: string;
}

/** Nur heute ersetzt (#72): die Übung, die im Plan stand. */
export interface ReplacedFrom {
  readonly exerciseId: string;
  readonly exerciseName: string;
}

/** Zielwerte, die im Training geändert werden können; `restSeconds` nur als Pausenphase eines Intervalls. */
export type AdjustedField = PlanValueField | 'restSeconds';

/** Kennzeichen des aktiven Satzes neben den Werten: Satzart, Anstrengung und Notiz (FA-LOG-04, FA-LOG-05). */
export interface SetMark {
  readonly setType?: SetType;
  readonly effort?: number;
  readonly note?: string;
}

/** Eine Übung des aktiven Trainings mit Zielsätzen aus dem Plan und den erfassten Sätzen. */
export interface WorkoutExercise {
  /** ID der Übung in der Einheit (`SessionExercise`), vom Gerät vergeben. */
  readonly id: string;
  readonly exerciseId: string;
  /** Momentaufnahme des Namens in der Sprache beim Start (für Historie und andere Geräte). */
  readonly exerciseName: string;
  readonly trackingType: TrackingType;
  /** Equipment-Klasse der Übung für die Gewichtsschritte (docs/02 §4.3a), bis Gym-Geräte kommen (#86). */
  readonly equipment?: string;
  readonly params?: Readonly<Record<string, number | string | boolean>>;
  readonly groupId?: string;
  readonly groupType?: PlanGroupType;
  /** Runden, Zeitfenster bzw. Minuten und Pause nach der Gruppe aus dem Plan (#70, ADR 0035). */
  readonly groupParams?: GroupParams;
  /** AMRAP und EMOM: Das Zeitfenster der Gruppe ist abgeschlossen (#70); erst dann ist die Übung fertig. */
  readonly groupDone?: boolean;
  readonly planExerciseId?: string;
  readonly targets: readonly SetTemplate[];
  /** Zuletzt erreichte Werte je Satz aus der lokalen Historie, beim Start festgehalten (FR-26). */
  readonly previous: readonly SetValues[];
  readonly loggedSets: readonly LoggedSet[];
  /** Im Training geänderte Werte früherer Sätze; gelten für die folgenden Sätze dieser Übung (FR-26). */
  readonly carry?: SetValues;
  /** Für den aktiven Satz geänderte Werte, bis er abgeschlossen ist. */
  readonly draft?: SetValues;
  /** Satzart, Anstrengung und Notiz des aktiven Satzes; gelten nur für ihn (anders als `draft`). */
  readonly mark?: SetMark;
  /** Halten auf Zeit: Countdown oder Stoppuhr, gewählt in diesem Training (FA-TYPE-06). */
  readonly timerMode?: TimerMode;
  /** Intervall: im Training geänderte Pausenphase in Sekunden; gilt für diesen und die folgenden Sätze (#71). */
  readonly intervalRest?: number;
  /** Erfassungsart und Parameter beim Start (#71); beim Abschluss wird nur Geändertes als Übungseinstellung gespeichert. */
  readonly settingBase?: SettingCandidate;
  /** Geräteeinstellungen dieser Übung (FA-SET-EX-02), im Training geändert; gelten sofort. */
  readonly equipmentSettings?: readonly EquipmentEntry[];
  /** Geräteeinstellungen beim Start, für „geändert“ und das Speichern beim Abschluss. */
  readonly equipmentSettingsAtStart?: readonly EquipmentEntry[];
  /** Übersprungen mit Grund (#72); zählt als erledigt, in der Planerfüllung als nicht erfüllt (FR-29). */
  readonly skipped?: SkipInfo;
  /** Nur heute ersetzt (#72): Kennzeichen im Akkordeon, zählt in der Planerfüllung als erfüllt (FR-29). */
  readonly replacedFrom?: ReplacedFrom;
  /** Spontan hinzugefügt (#72): steht in der Einheit, nicht im Plan, und zählt nicht zur Planerfüllung. */
  readonly added?: boolean;
  /**
   * Vielleicht doppelt (#72, ADR 0045): Sätze, die zwei Geräte unabhängig voneinander an dieser Übung erfasst haben;
   * vom Server beim Zusammenführen gesetzt. Beide bleiben, bis die Person einen löscht oder beide behält.
   */
  readonly possibleDuplicateSetIds?: readonly string[];
  /**
   * Im Training hinzugefügte Sätze über die Zielsätze hinaus („Noch ein Satz“, #74), gezählt wie Arbeitssätze (einseitig
   * je Seite). Sie stehen nicht im Plan und zählen nicht zur Planerfüllung; vorbelegt mit dem letzten Satz.
   */
  readonly extraSets?: number;
  /**
   * „Trotzdem behalten“ (#86): Die Übung ist in diesem Gym nicht ausführbar, die Person trainiert sie trotzdem. Gilt
   * nur für das genannte Gym; nach einem Gymwechsel wird erneut geprüft.
   */
  readonly gymKept?: string;
  /** Gewichtsschritt vom Gerät im Gym des Trainings (#86, FA-LOG-02); fehlt = Standard der Equipment-Klasse. */
  readonly weightStep?: { readonly kg: number; readonly device: string };
}

/**
 * Was von einer Übung im Training als Übungseinstellung gilt (#71, ADR 0044): Erfassungsart und ihre Parameter. Beim
 * Start festgehalten und beim Abschluss verglichen (`core/workout/workout-settings.ts`).
 */
export interface SettingCandidate {
  readonly trackingType: TrackingType;
  readonly unilateral?: boolean;
  readonly intervalWork?: number;
  readonly intervalRest?: number;
  readonly intervalRounds?: number;
  readonly restIntensity?: number;
  readonly timerMode?: TimerMode;
}

/**
 * Pause nach einem Satz (FA-WORK-04, #66). Nur Zeitstempel, nie gezählte Intervalle: Die Restzeit ergibt sich immer
 * aus `endsAt` und der Uhr, deshalb stimmt sie nach Bildschirmsperre, Hintergrund, Neuladen und auf einem anderen
 * Gerät (docs/02 §4.3a). Dieselbe Uhr nutzen später Halten, Intervall, AMRAP und EMOM.
 */
export interface RestTimer {
  /** ISO 8601, Abschluss des Satzes davor. */
  readonly startedAt: string;
  /** ISO 8601; „+30 s“ verschiebt ihn. */
  readonly endsAt: string;
  /** Gesamtlänge mit Verlängerungen, für den Ring und „von 2:00“. */
  readonly seconds: number;
}

/** Stand des aktiven Trainings, wie er in `active-workout.state` gespeichert und übertragen wird. */
export interface WorkoutState {
  readonly exercises: readonly WorkoutExercise[];
  /** Index der aktuellen (aufgeklappten) Übung. */
  readonly currentIndex: number;
  /** Laufende oder zuletzt abgelaufene Pause; fehlt nach „Überspringen“ und vor dem ersten Satz. */
  readonly rest?: RestTimer;
  /** Letzte Eingabe (ISO 8601) für das vergessene Ende (FA-RES-01). */
  readonly lastInputAt?: string;
  /** Laufender Timer eines Satzes (Halten, Intervall, Ausdauer, #69); höchstens einer im Training. */
  readonly timer?: SetTimer;
  /** Uhr einer AMRAP- bzw. EMOM-Gruppe (#70); höchstens eine im Training. */
  readonly roundClock?: RoundClock;
  /**
   * Zurückgenommene bzw. gelöschte Sätze (#72, ADR 0045): Der Server führt Stände zweier Geräte je Satz zusammen; ein
   * Satz, der hier steht, kommt dabei nicht zurück.
   */
  readonly removedSetIds?: readonly string[];
  /** Zähler der Sprachbefehle ohne Personenbezug (#74); gehen beim Abschluss nur als Kennzahl an den Server. */
  readonly voiceStats?: VoiceStats;
  /**
   * Hinweis zum Gym gesehen (#86, `TrainingHinweis`): Gym-ID bzw. `none` beim Training ohne Gym (einmal je Training,
   * FA-GYM-26). Nach einem Gymwechsel erscheint der Hinweis zum neuen Gym erneut.
   */
  readonly gymNotice?: string;
}

/**
 * Sprachbefehle eines Trainings (docs/02 §4.3a Qualitätssicherung): ausgeführt, zurückgenommen, nicht verstanden und
 * mit den Grundbefehlen ausgewertet (offline, Trainer aus oder Modell zu langsam, #113).
 */
export interface VoiceStats {
  readonly commands: number;
  readonly undone: number;
  readonly notUnderstood: number;
  readonly basicOnly?: number;
}

/**
 * Uhr einer AMRAP- bzw. EMOM-Gruppe (#70, ADR 0043). Wie Pause und Timer nur Zeitstempel: Restzeit, Minute und Ende
 * ergeben sich aus dem Start, der Länge des Zeitfensters und der Uhr.
 */
export interface RoundClock {
  readonly groupId: string;
  /** ISO 8601. */
  readonly startedAt: string;
  /** ISO 8601; „Vorzeitig beenden“ vor dem Ablauf. */
  readonly endedAt?: string;
  /** AMRAP: Wiederholungen der angefangenen Runde je Übung der Einheit (`WorkoutExercise.id`), nach dem Ende. */
  readonly partialReps?: Readonly<Record<string, number>>;
}

/** Verlängerung der Pause mit „+30 s“ (FA-WORK-04). */
export const REST_EXTENSION_SECONDS = 30;
/** Ohne Eingabe länger als diese Zeit gilt das Ende als vergessen (FA-RES-01). */
export const FORGOTTEN_END_MS = 30 * 60 * 1000;

/**
 * Zustände des Ablaufs: `ready` vor dem ersten Satz, `set` mit aktivem Satz, `finished` wenn alle geplanten Sätze
 * erfasst sind. „Übung fertig“ ist der Übergang, der zur nächsten Übung wechselt; die Pause (`rest`) liegt quer dazu.
 */
export type WorkoutPhase = 'ready' | 'set' | 'finished';

/** Aktives Training wie in der lokalen Tabelle. */
export interface ActiveWorkout {
  readonly id: string;
  readonly startedAt: string;
  readonly planId: string | null;
  readonly planName: string | null;
  readonly state: WorkoutState;
  /**
   * Gerät, auf dem das Training läuft (#72, FA-WORK-11); andere Geräte zeigen es nur an und bieten „Hier fortsetzen“.
   * `null` bei Trainings von vor #72: Dann erfasst jedes Gerät, das zuerst schreibt, übernimmt es.
   */
  readonly deviceId?: string | null;
  /** Letzte übertragene Änderung (vom Server, ISO 8601); `null`, solange nichts übertragen ist. */
  readonly lastUpdatedAt?: string | null;
  /** Gym des Trainings (#86, FA-GYM-27/28); leer mit `withoutGym` = ohne Gym, beides leer = von vor #86. */
  readonly gymId?: string | null;
  readonly withoutGym?: boolean;
  /** Wie das Gym bestimmt wurde; geht an die Einheit. */
  readonly gymSource?: GymSource | null;
  /** Trainingstag des Programms (#106); geht an die Einheit und zählt ihn als erledigt. */
  readonly programDayId?: string | null;
  /** Geplanter Tag („2026-11-24“), an dem der Trainingstag lag; nur zur Anzeige. */
  readonly plannedFor?: string | null;
}

export function toActiveWorkout(record: LocalRecord): ActiveWorkout {
  return {
    id: record.id,
    startedAt: String(record['startedAt'] ?? ''),
    planId: (record['planId'] as string | null | undefined) ?? null,
    planName: (record['planName'] as string | null | undefined) ?? null,
    state: readState(record['state']),
    deviceId: typeof record['deviceId'] === 'string' ? record['deviceId'] : null,
    lastUpdatedAt: isInstant(record['lastUpdatedAt']) ? record['lastUpdatedAt'] : null,
    gymId: typeof record['gymId'] === 'string' ? record['gymId'] : null,
    withoutGym: record['withoutGym'] === true,
    gymSource: GYM_SOURCES.includes(record['gymSource'] as GymSource)
      ? (record['gymSource'] as GymSource)
      : null,
    programDayId: typeof record['programDayId'] === 'string' ? record['programDayId'] : null,
    plannedFor: typeof record['plannedFor'] === 'string' ? record['plannedFor'] : null,
  };
}

/** Höchstzahl gemerkter zurückgenommener Sätze wie `ActiveWorkoutStateMerge.MAX_REMOVED`. */
export const MAX_REMOVED_SETS = 500;

/** Liest einen Stand, auch von älteren oder fremden Geräten; Unbekanntes wird leer. */
export function readState(value: unknown): WorkoutState {
  const state = (value ?? {}) as Partial<WorkoutState>;
  const exercises = Array.isArray(state.exercises)
    ? state.exercises.map((exercise) => ({
        ...exercise,
        targets: exercise.targets ?? [],
        previous: exercise.previous ?? [],
        loggedSets: exercise.loggedSets ?? [],
      }))
    : [];
  const index = typeof state.currentIndex === 'number' ? state.currentIndex : 0;
  return compact({
    exercises,
    currentIndex: Math.min(Math.max(index, 0), Math.max(exercises.length - 1, 0)),
    rest: readRest(state.rest),
    lastInputAt: isInstant(state.lastInputAt) ? state.lastInputAt : undefined,
    timer: readTimer(state.timer, exercises),
    roundClock: readRoundClock(state.roundClock, exercises),
    removedSetIds: Array.isArray(state.removedSetIds)
      ? state.removedSetIds.filter((id): id is string => typeof id === 'string')
      : undefined,
    voiceStats: readVoiceStats(state.voiceStats),
    gymNotice: typeof state.gymNotice === 'string' ? state.gymNotice : undefined,
  });
}

function readVoiceStats(value: unknown): VoiceStats | undefined {
  const stats = value as Partial<VoiceStats> | undefined;
  if (!stats || typeof stats !== 'object') return undefined;
  const count = (key: keyof VoiceStats): number => {
    const number = stats[key];
    return typeof number === 'number' && Number.isFinite(number) && number > 0
      ? Math.floor(number)
      : 0;
  };
  return {
    commands: count('commands'),
    undone: count('undone'),
    notUnderstood: count('notUnderstood'),
    ...(count('basicOnly') > 0 ? { basicOnly: count('basicOnly') } : {}),
  };
}

/** Zählt einen Sprachbefehl (#74). */
export function countVoice(state: WorkoutState, key: keyof VoiceStats): WorkoutState {
  const stats = state.voiceStats ?? { commands: 0, undone: 0, notUnderstood: 0 };
  return { ...state, voiceStats: { ...stats, [key]: (stats[key] ?? 0) + 1 } };
}

/** Sätze, die nicht in `known` stehen, als „per Sprache erfasst“ kennzeichnen (FA-VOICE-10). */
export function markVoiceSets(state: WorkoutState, known: ReadonlySet<string>): WorkoutState {
  let changed = false;
  const exercises = state.exercises.map((exercise) => {
    if (exercise.loggedSets.every((set) => known.has(set.id) || set.inputMethod === 'voice'))
      return exercise;
    changed = true;
    return {
      ...exercise,
      loggedSets: exercise.loggedSets.map((set) =>
        known.has(set.id) ? set : { ...set, inputMethod: 'voice' as const },
      ),
    };
  });
  return changed ? { ...state, exercises } : state;
}

/** IDs aller erfassten Sätze. */
export function loggedSetIds(state: WorkoutState): Set<string> {
  return new Set(state.exercises.flatMap((exercise) => exercise.loggedSets.map((set) => set.id)));
}

/** Der zuletzt erfasste Satz des Trainings (für „Rückgängig“ und „Letzten Satz korrigieren“). */
export function lastLoggedSet(
  state: WorkoutState,
): { readonly set: LoggedSet; readonly exerciseIndex: number } | null {
  let best: { set: LoggedSet; exerciseIndex: number } | null = null;
  state.exercises.forEach((exercise, exerciseIndex) => {
    for (const set of exercise.loggedSets)
      if (!best || set.completedAt >= best.set.completedAt) best = { set, exerciseIndex };
  });
  return best;
}

/** „Noch ein Satz“ (#74) geht bei Übungen außerhalb von Gruppen, die nicht übersprungen sind. */
export function canAddSet(exercise: WorkoutExercise): boolean {
  return !exercise.skipped && !exercise.groupId;
}

/**
 * „Noch ein Satz“ (#74): ein Satz mehr für die Übung (einseitig ein Paar), die damit aktuell wird. Der Satz steht nicht
 * im Plan und ist mit dem letzten Satz vorbelegt.
 */
export function addSet(state: WorkoutState, index: number, at: string): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise || !canAddSet(exercise)) return state;
  // Fehlen noch Sätze, kommt der neue nach ihnen
  const extra = (exercise.extraSets ?? 0) + (isSided(exercise) ? 2 : 1);
  return {
    ...replaceExercise(state, index, { ...exercise, extraSets: extra }),
    currentIndex: index,
    lastInputAt: at,
  };
}

function readRoundClock(
  value: unknown,
  exercises: readonly WorkoutExercise[],
): RoundClock | undefined {
  const clock = value as Partial<RoundClock> | undefined;
  if (
    !clock ||
    typeof clock.groupId !== 'string' ||
    !isInstant(clock.startedAt) ||
    !exercises.some(
      (exercise) => exercise.groupId === clock.groupId && isRoundFormat(exercise.groupType),
    )
  )
    return undefined;
  const partial: Record<string, number> = {};
  for (const [id, reps] of Object.entries(clock.partialReps ?? {}))
    if (typeof reps === 'number' && reps > 0) partial[id] = reps;
  return compact({
    groupId: clock.groupId,
    startedAt: clock.startedAt,
    endedAt: isInstant(clock.endedAt) ? clock.endedAt : undefined,
    partialReps: Object.keys(partial).length > 0 ? partial : undefined,
  });
}

/** Die Uhr eines AMRAP bzw. EMOM läuft zu diesem Zeitpunkt noch (weder abgelaufen noch vorzeitig beendet). */
export function roundClockRunning(state: WorkoutState, at: string): boolean {
  const clock = state.roundClock;
  if (!clock || clock.endedAt) return false;
  const member = state.exercises.find((exercise) => exercise.groupId === clock.groupId);
  const params = member?.groupParams;
  const seconds =
    member?.groupType === 'amrap'
      ? Math.max(params?.timeCapSeconds ?? 0, 0)
      : Math.max(params?.minutes ?? 0, 0) * 60;
  return Date.parse(at) < Date.parse(clock.startedAt) + seconds * 1000;
}

/** AMRAP und EMOM laufen auf einer Uhr der Gruppe; Supersatz und Zirkel Satz für Satz (#70). */
export function isRoundFormat(type: PlanGroupType | undefined): boolean {
  return type === 'amrap' || type === 'emom';
}

/** Supersatz und Zirkel: nach jedem Satz die nächste Übung der Gruppe, Pause nach der Runde (FA-TYPE-11). */
export function isAlternating(type: PlanGroupType | undefined): boolean {
  return type === 'superset' || type === 'circuit';
}

/** Übungen einer Gruppe im Training: zusammenhängend wie im Plan (ADR 0035), `end` exklusiv. */
export interface GroupRange {
  readonly groupId: string;
  readonly type: PlanGroupType;
  readonly params: GroupParams;
  readonly start: number;
  readonly end: number;
}

export function groupRange(state: WorkoutState, index: number): GroupRange | null {
  const exercise = state.exercises[index];
  if (!exercise?.groupId) return null;
  const id = exercise.groupId;
  let start = index;
  while (start > 0 && state.exercises[start - 1]!.groupId === id) start--;
  let end = index + 1;
  while (end < state.exercises.length && state.exercises[end]!.groupId === id) end++;
  return {
    groupId: id,
    type: exercise.groupType ?? 'superset',
    params: exercise.groupParams ?? {},
    start,
    end,
  };
}

/** Gruppe mit dieser ID (erste zusammenhängende Folge). */
export function groupById(state: WorkoutState, groupId: string): GroupRange | null {
  const index = state.exercises.findIndex((exercise) => exercise.groupId === groupId);
  return index < 0 ? null : groupRange(state, index);
}

/**
 * Laufende Runde von Supersatz und Zirkel (1-basiert): eins mehr als die wenigsten fertigen Sätze einer Übung der
 * Gruppe, höchstens die Rundenzahl.
 */
export function groupRound(state: WorkoutState, group: GroupRange): number {
  // Übersprungene Übungen (#72) halten die Runde nicht auf
  const all = state.exercises.slice(group.start, group.end);
  const open = all.filter((exercise) => !exercise.skipped);
  const members = open.length > 0 ? open : all;
  const least = Math.min(...members.map(doneCount));
  const rounds = Math.max(...members.map(plannedCount));
  return Math.min(least + 1, rounds);
}

/**
 * Zielsätze einer Planübung im Training (#70, ADR 0035): Supersatz und Zirkel in Runde r den Satz r (sonst den
 * letzten), AMRAP den ersten Satz als Ziel je Runde, EMOM je Minute dieser Übung (jede n-te Minute) den Satz ihrer
 * Minute. Ein Satzpaar links/rechts zählt als ein Satz. Ohne Gruppe bleiben die Sätze, wie sie sind.
 */
export function groupTargets(
  sets: readonly SetTemplate[],
  type: PlanGroupType | undefined,
  params: GroupParams | undefined,
  member: number,
  members: number,
): SetTemplate[] {
  if (!type || sets.length === 0) return sets.slice();
  const sided = isUnilateral(sets);
  const units: SetTemplate[][] = [];
  for (let index = 0; index < sets.length; index += sided ? 2 : 1)
    units.push(sets.slice(index, index + (sided ? 2 : 1)));
  const pick = (index: number) => units[Math.min(index, units.length - 1)]!;
  let count: number;
  switch (type) {
    case 'amrap':
      count = 1;
      break;
    case 'emom': {
      const minutes = Math.max(params?.minutes ?? 0, 1);
      count = Math.max(Math.ceil((minutes - member) / Math.max(members, 1)), 0);
      break;
    }
    default:
      count = Math.max(params?.rounds ?? units.length, 1);
  }
  return Array.from({ length: count }, (_, index) => pick(index)).flat();
}

function readTimer(value: unknown, exercises: readonly WorkoutExercise[]): SetTimer | undefined {
  const timer = value as Partial<SetTimer> | undefined;
  if (
    !timer ||
    typeof timer.setId !== 'string' ||
    !isInstant(timer.startedAt) ||
    !exercises.some((exercise) => exercise.id === timer.exerciseId)
  )
    return undefined;
  return compact({
    exerciseId: timer.exerciseId!,
    setId: timer.setId,
    startedAt: timer.startedAt,
    pausedAt: isInstant(timer.pausedAt) ? timer.pausedAt : undefined,
    pausedMs: typeof timer.pausedMs === 'number' && timer.pausedMs > 0 ? timer.pausedMs : undefined,
    mode: timer.mode === 'countdown' || timer.mode === 'stopwatch' ? timer.mode : undefined,
    targetSeconds:
      typeof timer.targetSeconds === 'number' && timer.targetSeconds > 0
        ? timer.targetSeconds
        : undefined,
    interval: readIntervalPlan(timer.interval),
  });
}

function readIntervalPlan(value: unknown): IntervalPlan | undefined {
  const plan = value as Partial<IntervalPlan> | undefined;
  if (
    !plan ||
    typeof plan.workSeconds !== 'number' ||
    typeof plan.restSeconds !== 'number' ||
    typeof plan.rounds !== 'number'
  )
    return undefined;
  return { workSeconds: plan.workSeconds, restSeconds: plan.restSeconds, rounds: plan.rounds };
}

function readRest(value: unknown): RestTimer | undefined {
  const rest = value as Partial<RestTimer> | undefined;
  if (!rest || !isInstant(rest.startedAt) || !isInstant(rest.endsAt)) return undefined;
  const seconds = typeof rest.seconds === 'number' && rest.seconds > 0 ? rest.seconds : 0;
  return { startedAt: rest.startedAt, endsAt: rest.endsAt, seconds };
}

function isInstant(value: unknown): value is string {
  return typeof value === 'string' && !Number.isNaN(Date.parse(value));
}

/** Felder, die der aktive Satz je Erfassungsart zeigt (ohne Pause); Gewicht zuerst wie im Artboard „Training“. */
export function valueFields(type: TrackingType): PlanValueField[] {
  const fields = TRACKING_SPECS[type].fields.filter(
    (field): field is PlanValueField => field !== 'restSeconds',
  );
  return [...fields].sort((a, b) => (a === 'weightKg' ? -1 : b === 'weightKg' ? 1 : 0));
}

/** Eingaben für die Vorbelegung eines Satzes, je Quelle (FR-26). */
export interface PrefillSources {
  /** Für diesen Satz im Training geändert. */
  readonly draft?: SetValues;
  /** In früheren Sätzen dieser Übung im Training geändert. */
  readonly carry?: SetValues;
  /** Zielwert des Plans (Progression aus dem Programm ab #106). */
  readonly target?: SetTemplate;
  /** Zuletzt erreichter Wert aus der lokalen Historie. */
  readonly previous?: SetValues;
  /** Gewichtsschritt des Geräts (#86): Ziel- und Historienwerte werden darauf gerundet (FR-17). */
  readonly stepKg?: number;
}

/**
 * Vorbelegung eines Satzes nach FR-26, je Feld: im Training geänderter Wert, Zielwert des Plans, zuletzt erreichter
 * Wert, Standardwert der Erfassungsart. Felder, die die Art nicht kennt, fehlen; optionale Felder (Zusatzgewicht)
 * bleiben ohne Quelle leer.
 */
export function prefill(type: TrackingType, sources: PrefillSources): SetValues {
  const spec = TRACKING_SPECS[type];
  const result: Record<string, number> = {};
  for (const field of valueFields(type)) {
    const changed = sources.draft?.[field] ?? sources.carry?.[field];
    const value =
      changed ??
      sources.target?.[field] ??
      sources.previous?.[field] ??
      (spec.required.includes(field) || field === 'weightKg' ? defaultFor(type, field) : undefined);
    if (value === undefined) continue;
    // Im Training geänderte Werte bleiben, wie sie sind; vorbelegte folgen den Schritten des Geräts
    result[field] =
      field === 'weightKg'
        ? normalizeKg(changed === undefined ? roundToStep(value, sources.stepKg) : value)
        : value;
  }
  for (const field of LOG_ONLY_FIELDS[type] ?? []) {
    const value = sources.draft?.[field];
    if (value !== undefined) result[field] = value;
  }
  return result;
}

/**
 * Standardwert; das Gewicht nur dort, wo es Last oder Unterstützung ist (bei Körpergewicht bleibt das Zusatzgewicht
 * leer, „+ Zusatzgewicht“).
 */
function defaultFor(type: TrackingType, field: PlanValueField): number | undefined {
  const role = TRACKING_SPECS[type].weightRole;
  if (field === 'weightKg' && role !== 'load' && role !== 'assist') return undefined;
  return defaultValue(type, field);
}

/** Der Satz, der als Nächstes erfasst wird, mit seiner Vorbelegung. */
export interface ActiveSet {
  readonly exerciseIndex: number;
  /** Index des Zielsatzes in der Übung (0-basiert): gezählt werden nur Arbeitssätze, keine Aufwärmsätze. */
  readonly setIndex: number;
  /** Nummer des Satzes, wie die Person ihn sieht (1-basiert); einseitig zählt ein Paar als ein Satz. */
  readonly number: number;
  readonly target?: SetTemplate;
  readonly values: SetValues;
  readonly setType: SetType;
  readonly effort?: number;
  readonly note?: string;
  /** Seite bei einseitigen Übungen (FA-TYPE-07). */
  readonly side?: SetSide;
  /** Die andere Seite desselben Satzes: links schon erfasst, rechts noch vorbelegt. */
  readonly partner?: { readonly side: SetSide; readonly values: SetValues; readonly done: boolean };
}

/** Erfasste Arbeitssätze (ohne Aufwärmsätze); sie zählen gegen die Zielsätze. */
export function workSets(exercise: WorkoutExercise): LoggedSet[] {
  return exercise.loggedSets.filter((set) => set.setType !== 'warmup');
}

/** Einseitig: Sätze je Seite als Paare links/rechts (FA-TYPE-07). */
export function isSided(exercise: WorkoutExercise): boolean {
  return isUnilateral(exercise.targets) || exercise.loggedSets.some((set) => set.side);
}

export function isExerciseDone(exercise: WorkoutExercise): boolean {
  if (exercise.skipped) return true;
  // AMRAP und EMOM: fertig erst mit dem Ende des Zeitfensters, nicht nach einer bestimmten Zahl an Sätzen
  if (isRoundFormat(exercise.groupType)) return exercise.groupDone === true;
  return workSets(exercise).length >= requiredSets(exercise);
}

/**
 * Mindestzahl der Arbeitssätze: die Zielsätze, sonst einer. Eine Übung ohne Zielsätze mit erfassten Sätzen entsteht nur
 * beim Wechsel der Art nach reinen Aufwärmsätzen (`changeExerciseType`) und braucht keinen weiteren.
 */
function requiredSets(exercise: WorkoutExercise): number {
  const extra = exercise.extraSets ?? 0;
  if (exercise.targets.length > 0) return exercise.targets.length + extra;
  return (exercise.loggedSets.length > 0 ? 0 : 1) + extra;
}

export function phaseOf(state: WorkoutState): WorkoutPhase {
  if (state.exercises.length === 0 || state.exercises.every(isExerciseDone)) return 'finished';
  return state.exercises.some((exercise) => exercise.loggedSets.length > 0) ? 'set' : 'ready';
}

/** Beschriftung eines erfassten Satzes: Nummer (Aufwärmsätze ohne), Seite. */
export interface SetLabel {
  readonly number?: number;
  readonly side?: SetSide;
  readonly warmup: boolean;
  /** AMRAP: Runde des Satzes, `partial` bei der angefangenen Runde (#70). */
  readonly round?: number;
  readonly partial?: boolean;
  /** EMOM: Minute des Satzes (#70). */
  readonly minute?: number;
}

/**
 * Nummern der erfassten Sätze: Aufwärmsätze tragen keine, einseitig teilen sich linke und rechte Seite eine Nummer
 * (wie `secondSide` in `metrics.ts`).
 */
export function setLabels(exercise: WorkoutExercise): SetLabel[] {
  let number = 0;
  let before: LoggedSet | undefined;
  return exercise.loggedSets.map((set) => {
    if (exercise.groupType === 'amrap' && set.round !== undefined)
      return compact({ round: set.round, partial: set.partial, side: set.side, warmup: false });
    if (exercise.groupType === 'emom' && set.round !== undefined)
      return compact({ minute: set.round, side: set.side, warmup: false });
    const warmup = set.setType === 'warmup';
    const second = set.side === 'right' && before?.side === 'left';
    before = set;
    if (warmup) return compact({ side: set.side, warmup });
    if (!second) number++;
    return compact({ number, side: set.side, warmup });
  });
}

/** Geplante Sätze, wie die Person sie zählt (einseitig Paare), mindestens die erfassten und mindestens einer. */
export function plannedCount(exercise: WorkoutExercise): number {
  // Übersprungen (#72): Was nicht mehr kommt, zählt im Fortschritt nicht mit
  if (exercise.skipped) return doneCount(exercise);
  const sets = exercise.targets.length + (exercise.extraSets ?? 0);
  const planned = isSided(exercise) ? Math.ceil(sets / 2) : sets;
  return Math.max(planned, doneCount(exercise), Math.min(requiredSets(exercise), 1));
}

/** Fertige Sätze, wie die Person sie zählt: einseitig erst, wenn beide Seiten erfasst sind. */
export function doneCount(exercise: WorkoutExercise): number {
  const work = workSets(exercise);
  if (!isSided(exercise)) return work.length;
  let done = 0;
  for (let i = 0; i < work.length; i++) {
    if (work[i]!.side === 'left' && work[i + 1]?.side === 'right') i++;
    else if (work[i]!.side === 'left') continue;
    done++;
  }
  return done;
}

/**
 * Seite des nächsten Satzes einseitiger Übungen: nach einer linken Seite die rechte, sonst links. So bleiben auch
 * Aufwärmsätze Paare, obwohl sie keinen Zielsatz verbrauchen.
 */
function nextSide(exercise: WorkoutExercise): SetSide | undefined {
  if (!isSided(exercise)) return undefined;
  const last = exercise.loggedSets.at(-1);
  return last?.side === 'left' ? 'right' : 'left';
}

export function activeSet(state: WorkoutState): ActiveSet | null {
  const exercise = state.exercises[state.currentIndex];
  // AMRAP und EMOM erfassen über die Uhr der Gruppe (`round-format.ts`), nicht Satz für Satz
  if (!exercise || isExerciseDone(exercise) || isRoundFormat(exercise.groupType)) return null;
  const setIndex = workSets(exercise).length;
  const side = nextSide(exercise);
  const last = exercise.loggedSets.at(-1);
  // Die rechte Seite gehört zum Satz der linken und übernimmt deren Satzart
  const pairedLeft = side === 'right' ? last : undefined;
  const inherited = pairedLeft?.setType;
  const setType = exercise.mark?.setType ?? inherited ?? 'normal';
  // Aufwärmen links verbraucht keinen Zielsatz: rechts gilt dann der Zielsatz der rechten Seite des nächsten Paars
  const targetIndex = pairedLeft?.setType === 'warmup' ? setIndex + 1 : setIndex;
  const target = exercise.targets[targetIndex];
  // Hinzugefügter Satz ohne Zielsatz (#74): wie der letzte Arbeitssatz dieser Seite
  const extra =
    !target && targetIndex >= exercise.targets.length
      ? [...workSets(exercise)].reverse().find((set) => set.side === side)
      : undefined;
  const values = prefill(exercise.trackingType, {
    draft: exercise.draft,
    carry: exercise.carry,
    target,
    previous: exercise.previous[targetIndex] ?? (extra ? pickValues(extra) : undefined),
    stepKg: exercise.weightStep?.kg,
  });
  const labels = setLabels(exercise);
  const number = pairedLeft
    ? (labels.at(-1)?.number ?? doneCount(exercise) + 1)
    : doneCount(exercise) + 1;
  let partner: ActiveSet['partner'];
  if (pairedLeft) partner = { side: 'left', values: pickValues(pairedLeft), done: true };
  else if (side === 'left') {
    const right = exercise.targets[setIndex + 1];
    partner = {
      side: 'right',
      values: prefill(exercise.trackingType, {
        carry: { ...exercise.carry, ...exercise.draft },
        target: right,
        previous: exercise.previous[setIndex + 1],
        stepKg: exercise.weightStep?.kg,
      }),
      done: false,
    };
  }
  return compact({
    exerciseIndex: state.currentIndex,
    setIndex,
    number,
    target,
    values,
    setType,
    effort: exercise.mark?.effort,
    note: exercise.mark?.note,
    side,
    partner,
  });
}

/** Ändert Satzart, Anstrengung oder Notiz des aktiven Satzes; `undefined` nimmt Anstrengung bzw. Notiz zurück. */
export function markSet(state: WorkoutState, mark: SetMark): WorkoutState {
  const exercise = state.exercises[state.currentIndex];
  if (!exercise || isExerciseDone(exercise)) return state;
  const next = { ...exercise.mark, ...mark };
  for (const key of Object.keys(mark) as (keyof SetMark)[])
    if (mark[key] === undefined) delete (next as Record<string, unknown>)[key];
  const cleaned = compact(next);
  const updated: WorkoutExercise = { ...exercise, mark: cleaned };
  if (Object.keys(cleaned).length === 0) delete (updated as { mark?: SetMark }).mark;
  return replaceExercise(state, state.currentIndex, updated);
}

/** Nächste Satzart beim Tippen (normal → Aufwärmen → Drop → Versagen → normal). */
export function nextSetType(type: SetType): SetType {
  return SET_TYPES[(SET_TYPES.indexOf(type) + 1) % SET_TYPES.length]!;
}

/** Ändert einen Wert des aktiven Satzes („im Training geänderter Wert“). */
export function adjust(state: WorkoutState, field: ValueField, value: number): WorkoutState {
  const exercise = state.exercises[state.currentIndex];
  if (!exercise || isExerciseDone(exercise)) return state;
  const normalized = field === 'weightKg' ? normalizeKg(value) : value;
  return replaceExercise(state, state.currentIndex, {
    ...exercise,
    draft: { ...exercise.draft, [field]: normalized },
  });
}

/**
 * Felder des aktiven Satzes, die die Person gegenüber dem Zielsatz geändert hat (#71): im Training geänderte Werte
 * (`draft`, `carry`), die vom Ziel abweichen; gemessene Werte eines Timers zählen nicht. Beim Intervall auch die
 * Pausenphase.
 */
function adjustedFields(
  exercise: WorkoutExercise,
  active: ActiveSet,
  measured: SetValues | undefined,
): AdjustedField[] {
  const target = active.target;
  if (!target) return [];
  const fields: AdjustedField[] = valueFields(exercise.trackingType).filter((field) => {
    if (measured?.[field] !== undefined) return false;
    const changed = exercise.draft?.[field] ?? exercise.carry?.[field];
    return changed !== undefined && changed !== target[field];
  });
  if (
    exercise.trackingType === 'interval' &&
    exercise.intervalRest !== undefined &&
    exercise.intervalRest !== target.restSeconds
  )
    fields.push('restSeconds');
  return fields;
}

/** Ändert die Pausenphase eines Intervalls im Training (#71); gilt für diesen und die folgenden Sätze. */
export function adjustIntervalRest(state: WorkoutState, seconds: number): WorkoutState {
  const exercise = state.exercises[state.currentIndex];
  if (!exercise || exercise.trackingType !== 'interval' || isExerciseDone(exercise)) return state;
  if (state.timer?.exerciseId === exercise.id) return state;
  return replaceExercise(state, state.currentIndex, {
    ...exercise,
    intervalRest: Math.max(0, Math.round(seconds)),
  });
}

/** Ersetzt die Geräteeinstellungen aller Übungen des Trainings mit dieser Übung (#71). */
export function changeEquipmentSettings(
  state: WorkoutState,
  exerciseId: string,
  entries: readonly EquipmentEntry[],
): WorkoutState {
  if (!state.exercises.some((exercise) => exercise.exerciseId === exerciseId)) return state;
  return {
    ...state,
    exercises: state.exercises.map((exercise) =>
      exercise.exerciseId === exerciseId
        ? compact({ ...exercise, equipmentSettings: entries.length > 0 ? entries : undefined })
        : exercise,
    ),
  };
}

/** Ergebnis von `completeSet`. */
export interface Completion {
  readonly state: WorkoutState;
  readonly set: LoggedSet;
  readonly exerciseIndex: number;
  /** Nummer des Satzes in der Übung (1-basiert) für die Bestätigung; einseitig die Nummer des Paars. */
  readonly number: number;
  /** Die Übung ist fertig, die Anzeige ist zur nächsten gewechselt (FA-WORK-06). */
  readonly advanced: boolean;
  /** Länge der Pause, die mit dem Satz beginnt; 0 ohne Pause (letzter Satz, Intervall, Ausdauer). */
  readonly restSeconds: number;
}

/**
 * Schließt den aktiven Satz mit seinen vorbelegten bzw. geänderten Werten ab (FA-LOG-01). Geänderte Werte gelten
 * danach für die folgenden Sätze; ist die Übung fertig, wird die nächste offene Übung aktuell (FA-WORK-06). Danach
 * startet die Pause aus dem Plan (FA-WORK-04), außer nach dem letzten Satz des Trainings.
 */
export function completeSet(
  state: WorkoutState,
  id: string,
  completedAt: string,
  inputMethod: InputMethod = 'tap',
  measured?: { readonly values: SetValues; readonly startedAt: string },
): Completion | null {
  const active = activeSet(state);
  if (!active) return null;
  const exercise = state.exercises[active.exerciseIndex]!;
  const alternating = isAlternating(exercise.groupType) && !!exercise.groupId;
  const adjusted = adjustedFields(exercise, active, measured?.values);
  const set: LoggedSet = compact({
    id,
    ...active.values,
    ...measured?.values,
    intensityUnit:
      active.values.intensityValue === undefined
        ? undefined
        : (active.target?.intensityUnit ?? 'level'),
    side: active.side ?? active.target?.side,
    setType: active.setType,
    effort: active.effort,
    note: active.note,
    inputMethod,
    startedAt: measured?.startedAt,
    completedAt,
    // Supersatz und Zirkel: Runde = Nummer des Satzes (#70)
    round: alternating && active.setType !== 'warmup' ? active.number : undefined,
    adjusted: adjusted.length > 0 && active.setType !== 'warmup' ? adjusted : undefined,
  });
  const updated: WorkoutExercise = {
    ...exercise,
    loggedSets: [...exercise.loggedSets, set],
    carry: exercise.draft ? { ...exercise.carry, ...exercise.draft } : exercise.carry,
    draft: undefined,
    mark: undefined,
  };
  // Ein laufender Timer dieser Übung gehört zum eben erfassten Satz
  let next = withoutTimer(replaceExercise(state, active.exerciseIndex, updated), exercise.id);
  let advanced = isExerciseDone(updated);
  let rest = restAfter(exercise.trackingType, active.target);
  const group = alternating ? groupRange(next, active.exerciseIndex) : null;
  if (group && doneCount(updated) > doneCount(exercise)) {
    // Supersatz und Zirkel (FA-TYPE-11): weiter zur nächsten Übung der Gruppe, Pause erst nach der Runde
    const following = nextInGroup(next, group, active.exerciseIndex);
    if (following !== null) {
      next = { ...next, currentIndex: following };
      rest = 0;
    } else {
      next = {
        ...next,
        currentIndex: firstOpenInGroup(next, group) ?? nextOpen(next, group.end - 1),
      };
      rest = Math.max(0, Math.round(group.params.restAfterSeconds ?? 0));
    }
    advanced = next.currentIndex !== active.exerciseIndex;
  } else if (advanced) next = { ...next, currentIndex: nextOpen(next, active.exerciseIndex) };
  const restSeconds = phaseOf(next) === 'finished' ? 0 : rest;
  next = withRest(
    { ...next, lastInputAt: completedAt },
    restSeconds > 0 ? startRest(completedAt, restSeconds) : undefined,
  );
  return {
    state: next,
    set,
    exerciseIndex: active.exerciseIndex,
    number: active.number,
    advanced,
    restSeconds,
  };
}

/**
 * Nächste Übung der Gruppe in dieser Runde nach `index` (im Kreis): offen und mit weniger fertigen Sätzen als die eben
 * erfasste. `null`, wenn die Runde fertig ist.
 */
function nextInGroup(state: WorkoutState, group: GroupRange, index: number): number | null {
  const done = doneCount(state.exercises[index]!);
  const size = group.end - group.start;
  for (let step = 1; step < size; step++) {
    const candidate = group.start + ((index - group.start + step) % size);
    const exercise = state.exercises[candidate]!;
    if (!isExerciseDone(exercise) && doneCount(exercise) < done) return candidate;
  }
  return null;
}

/** Erste offene Übung der Gruppe mit den wenigsten fertigen Sätzen (Beginn der nächsten Runde); `null` ohne. */
function firstOpenInGroup(state: WorkoutState, group: GroupRange): number | null {
  let best: number | null = null;
  for (let index = group.start; index < group.end; index++) {
    const exercise = state.exercises[index]!;
    if (isExerciseDone(exercise)) continue;
    if (best === null || doneCount(exercise) < doneCount(state.exercises[best]!)) best = index;
  }
  return best;
}

/**
 * Pause nach einem Satz in Sekunden: Planwert des Satzes, sonst Standard der Erfassungsart. Intervall (Pause ist eine
 * Phase im Satz) und Ausdauer kennen keine Satzpause; ihr Timer kommt mit #69.
 */
export function restAfter(type: TrackingType, target: SetTemplate | undefined): number {
  if (type === 'interval' || !TRACKING_SPECS[type].fields.includes('restSeconds')) return 0;
  const seconds = target?.restSeconds ?? defaultValue(type, 'restSeconds');
  return Math.max(0, Math.round(seconds));
}

export function startRest(at: string, seconds: number): RestTimer {
  return {
    startedAt: at,
    endsAt: new Date(Date.parse(at) + seconds * 1000).toISOString(),
    seconds,
  };
}

/** Restzeit der Pause in Millisekunden; 0 ohne oder nach der Pause. */
export function restRemaining(state: WorkoutState, now: number): number {
  return state.rest ? Math.max(0, Date.parse(state.rest.endsAt) - now) : 0;
}

export function isResting(state: WorkoutState, now: number): boolean {
  return restRemaining(state, now) > 0;
}

/** „Überspringen“ (FA-WORK-04): Die Pause endet sofort. */
export function skipRest(state: WorkoutState, at: string): WorkoutState {
  if (!state.rest) return state;
  return withRest({ ...state, lastInputAt: at }, undefined);
}

/** „+30 s“ (FA-WORK-04): verlängert die laufende Pause; eine abgelaufene beginnt mit 30 s neu. */
export function extendRest(
  state: WorkoutState,
  at: string,
  seconds = REST_EXTENSION_SECONDS,
): WorkoutState {
  const now = Date.parse(at);
  const rest = state.rest;
  const next: RestTimer =
    rest && Date.parse(rest.endsAt) > now
      ? {
          ...rest,
          endsAt: new Date(Date.parse(rest.endsAt) + seconds * 1000).toISOString(),
          seconds: rest.seconds + seconds,
        }
      : startRest(at, seconds);
  return { ...state, rest: next, lastInputAt: at };
}

// --- Timer des Satzes (#69) ---

/**
 * Ablauf des Intervalls für den aktiven Satz: Arbeitszeit und Runden wie vorbelegt, Pausenzeit wie im Training
 * geändert (#71), sonst aus dem Plan.
 */
export function intervalPlanOf(active: ActiveSet, exercise?: WorkoutExercise): IntervalPlan {
  return {
    workSeconds: Math.max(
      active.values.durationSeconds ?? defaultValue('interval', 'durationSeconds'),
      1,
    ),
    restSeconds: Math.max(
      exercise?.intervalRest ??
        active.target?.restSeconds ??
        defaultValue('interval', 'restSeconds'),
      0,
    ),
    rounds: Math.max(active.values.rounds ?? defaultValue('interval', 'rounds'), 1),
  };
}

/** Halten auf Zeit: Countdown, wenn eine Zielzeit da ist, sonst Stoppuhr; die Wahl im Training gilt weiter. */
export function timerModeOf(exercise: WorkoutExercise, active: ActiveSet | null): TimerMode {
  return exercise.timerMode ?? (active?.values.durationSeconds ? 'countdown' : 'stopwatch');
}

/** Wechselt zwischen Countdown und Stoppuhr für die Übung (FA-TYPE-06), nur solange kein Timer läuft. */
export function setTimerMode(state: WorkoutState, index: number, mode: TimerMode): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise || state.timer?.exerciseId === exercise.id) return state;
  return replaceExercise(state, index, { ...exercise, timerMode: mode });
}

/**
 * Startet den Timer des aktiven Satzes („Start“). Eine laufende Pause endet damit (der Satz beginnt). Nur bei Halten,
 * Intervall und Ausdauer; ein schon laufender Timer bleibt.
 */
export function startTimer(state: WorkoutState, setId: string, at: string): WorkoutState {
  const active = activeSet(state);
  const exercise = active ? state.exercises[active.exerciseIndex] : undefined;
  if (!active || !exercise || !isTimed(exercise.trackingType) || state.timer) return state;
  // Neben der laufenden Uhr eines AMRAP bzw. EMOM läuft kein Satz-Timer (ADR 0043)
  if (roundClockRunning(state, at)) return state;
  const base = { exerciseId: exercise.id, setId, startedAt: at };
  let timer: SetTimer;
  switch (exercise.trackingType) {
    case 'hold_time': {
      const mode = timerModeOf(exercise, active);
      timer = compact({
        ...base,
        mode,
        targetSeconds: mode === 'countdown' ? active.values.durationSeconds : undefined,
      });
      break;
    }
    case 'interval':
      timer = { ...base, interval: intervalPlanOf(active, exercise) };
      break;
    default:
      timer = compact({ ...base, targetSeconds: active.target?.durationSeconds });
  }
  return { ...withRest(state, undefined), timer, lastInputAt: at };
}

/** „Pause“ im Intervall bzw. bei Ausdauer: Die Zeit steht, bis „Weiter“. */
export function pauseTimer(state: WorkoutState, at: string): WorkoutState {
  const timer = state.timer;
  if (!timer || timer.pausedAt) return state;
  return { ...state, timer: { ...timer, pausedAt: at }, lastInputAt: at };
}

export function resumeTimer(state: WorkoutState, at: string): WorkoutState {
  const timer = state.timer;
  if (!timer?.pausedAt) return state;
  const paused = Math.max(0, Date.parse(at) - Date.parse(timer.pausedAt));
  const next: SetTimer = { ...timer, pausedMs: (timer.pausedMs ?? 0) + paused };
  delete (next as { pausedAt?: string }).pausedAt;
  return { ...state, timer: next, lastInputAt: at };
}

/** Verwirft den Timer ohne Satz. */
export function cancelTimer(state: WorkoutState, at: string): WorkoutState {
  if (!state.timer) return state;
  return { ...withoutTimer(state), lastInputAt: at };
}

/** Index der Übung des laufenden Timers; -1 ohne. */
export function timerExerciseIndex(state: WorkoutState): number {
  const timer = state.timer;
  return timer ? state.exercises.findIndex((exercise) => exercise.id === timer.exerciseId) : -1;
}

/**
 * Gemessene Werte zum Zeitpunkt `at`: Halten die gehaltene Zeit (rückwärts höchstens die Zielzeit), Intervall die
 * Runden mit vollständiger Arbeitsphase und die Arbeitszeit je Runde, Ausdauer die Dauer.
 */
export function measuredValues(timer: SetTimer, type: TrackingType, at: number): SetValues {
  const elapsed = timerElapsed(timer, at);
  if (type === 'interval' && timer.interval) {
    const position = intervalPosition(timer.interval, elapsed);
    return { durationSeconds: timer.interval.workSeconds, rounds: position.completedRounds };
  }
  const seconds = wholeSeconds(elapsed);
  if (type === 'hold_time' && timer.mode === 'countdown' && timer.targetSeconds)
    return { durationSeconds: Math.min(seconds, timer.targetSeconds) };
  return { durationSeconds: seconds };
}

/**
 * „Stopp“ bzw. „Beenden“ oder das Ende von selbst: schließt den Satz des Timers mit den gemessenen Werten ab. `at` ist
 * der Abschluss; endet der Timer von selbst, der berechnete Endzeitpunkt (auch wenn die App erst später wieder läuft).
 * Ohne erreichte Zeit bzw. Runde wird der Timer nur verworfen (`null`).
 */
export function stopTimer(
  state: WorkoutState,
  at: string,
  inputMethod: InputMethod = 'tap',
): Completion | null {
  const timer = state.timer;
  const index = timerExerciseIndex(state);
  const exercise = state.exercises[index];
  if (!timer || !exercise) return null;
  const due = timerDueAt(timer);
  const end = due !== null ? Math.min(Date.parse(at), due) : Date.parse(at);
  const values = measuredValues(timer, exercise.trackingType, end);
  const reached =
    exercise.trackingType === 'interval'
      ? (values.rounds ?? 0) > 0
      : (values.durationSeconds ?? 0) > 0;
  if (!reached) return null;
  const completedAt = new Date(end).toISOString();
  const result = completeSet(
    { ...state, currentIndex: index },
    timer.setId,
    completedAt,
    inputMethod,
    { values, startedAt: timer.startedAt },
  );
  // Endet der Timer, während eine andere Übung offen ist, bleibt sie offen (kein Sprung zur Übung des Timers)
  if (!result || state.currentIndex === index) return result;
  return { ...result, state: { ...result.state, currentIndex: state.currentIndex } };
}

/** Intensität der laufenden Pausenphase eines Intervalls (`params.restIntensity`), nur für dieses Training. */
export function adjustRestIntensity(state: WorkoutState, value: number): WorkoutState {
  const index = timerExerciseIndex(state);
  const exercise = state.exercises[index];
  if (!exercise) return state;
  return replaceExercise(state, index, {
    ...exercise,
    params: { ...exercise.params, [REST_INTENSITY_PARAM]: value },
  });
}

function withoutTimer(state: WorkoutState, exerciseId?: string): WorkoutState {
  if (!state.timer || (exerciseId !== undefined && state.timer.exerciseId !== exerciseId))
    return state;
  const next: WorkoutState = { ...state };
  delete (next as { timer?: SetTimer }).timer;
  return next;
}

/** Merkt eine Eingabe (Wert, Wechsel der Übung, Korrektur) für das vergessene Ende (FA-RES-01). */
export function touch(state: WorkoutState, at: string): WorkoutState {
  return { ...state, lastInputAt: at };
}

function withRest(state: WorkoutState, rest: RestTimer | undefined): WorkoutState {
  const others: WorkoutState = { ...state };
  delete (others as { rest?: RestTimer }).rest;
  return rest ? { ...others, rest } : others;
}

/**
 * Nimmt einen eben erfassten Satz zurück (FA-LOG-03, „Rückgängig“): Der Satz verschwindet, seine Übung wird wieder
 * aktuell und seine Werte stehen wieder im aktiven Satz.
 */
export function undoSet(state: WorkoutState, setId: string): WorkoutState {
  const index = state.exercises.findIndex((exercise) =>
    exercise.loggedSets.some((set) => set.id === setId),
  );
  if (index < 0) return state;
  const exercise = state.exercises[index]!;
  const set = exercise.loggedSets.find((item) => item.id === setId)!;
  if (exercise.groupType === 'amrap' && set.round !== undefined && !set.partial) {
    // „Runde fertig“ erfasst alle Übungen der Gruppe: Rückgängig nimmt die ganze Runde zurück (#70)
    const round = state.exercises
      .filter((item) => item.groupId === exercise.groupId)
      .flatMap((item) => item.loggedSets)
      .filter((logged) => !logged.partial && logged.round === set.round)
      .map((logged) => logged.id);
    return withRemoved(
      {
        ...state,
        exercises: state.exercises.map((item) =>
          item.groupId === exercise.groupId
            ? {
                ...item,
                loggedSets: item.loggedSets.filter(
                  (logged) => logged.partial || logged.round !== set.round,
                ),
              }
            : item,
        ),
      },
      round,
    );
  }
  const restored = replaceExercise(withRemoved(state, [setId]), index, {
    ...exercise,
    loggedSets: exercise.loggedSets.filter((item) => item.id !== setId),
    draft: undoneDraft(exercise.trackingType, set),
    mark: markOf(set),
  });
  // Die Pause gehörte zum zurückgenommenen Satz; ein Timer dieser Übung gilt einem anderen Satz
  return withRest(withoutTimer({ ...restored, currentIndex: index }, exercise.id), undefined);
}

/** Werte, die ein Timer misst (`measuredValues`), je Erfassungsart. */
const MEASURED_FIELDS: Readonly<Partial<Record<TrackingType, readonly ValueField[]>>> = {
  hold_time: ['durationSeconds'],
  interval: ['rounds'],
  endurance: ['durationSeconds'],
};

/**
 * Werte eines zurückgenommenen Satzes für den aktiven Satz. Mit Timer erfasst (#69) waren die gemessenen Werte keine
 * Eingabe: Sie würden sonst die Zielzeit bzw. die Runden des nächsten Starts und als geänderte Werte auch die folgenden
 * Sätze bestimmen (eine nach 12 s gestoppte Plank hätte danach 12 s als Ziel).
 */
function undoneDraft(type: TrackingType, set: LoggedSet): SetValues | undefined {
  const values: Record<string, unknown> = { ...pickValues(set) };
  if (set.startedAt) for (const field of MEASURED_FIELDS[type] ?? []) delete values[field];
  return Object.keys(values).length > 0 ? (values as SetValues) : undefined;
}

/** Satzart, Anstrengung und Notiz eines erfassten Satzes (für Rückgängig und Korrektur). */
export function markOf(set: LoggedSet): SetMark | undefined {
  const mark = compact({
    setType: set.setType === 'normal' ? undefined : set.setType,
    effort: set.effort,
    note: set.note,
  });
  return Object.keys(mark).length > 0 ? mark : undefined;
}

/**
 * Korrigiert die Werte eines erfassten Satzes (FA-LOG-03), auch nach dem Wechsel zur nächsten Übung. Mit `mark` auch
 * Satzart, Anstrengung und Notiz; fehlen Anstrengung oder Notiz dort, werden sie entfernt.
 */
export function correctSet(
  state: WorkoutState,
  setId: string,
  values: SetValues,
  mark?: SetMark,
): WorkoutState {
  return mapSet(state, setId, (set) => {
    const weightKg = values.weightKg === undefined ? set.weightKg : normalizeKg(values.weightKg);
    const intensityValue = values.intensityValue ?? set.intensityValue;
    const marked: LoggedSet = mark
      ? {
          ...set,
          setType: mark.setType ?? 'normal',
          effort: mark.effort,
          note: mark.note?.trim() || undefined,
        }
      : set;
    return compact({
      ...marked,
      ...values,
      weightKg,
      // Intensität nur mit Einheit (der Server lehnt sonst die ganze Einheit ab); nachgetragen gilt „Stufe“
      intensityUnit: intensityValue === undefined ? undefined : (set.intensityUnit ?? 'level'),
    });
  });
}

/** Löscht einen erfassten Satz; eine schon fertige Übung ist danach wieder offen. */
export function deleteSet(state: WorkoutState, setId: string): WorkoutState {
  const index = state.exercises.findIndex((exercise) =>
    exercise.loggedSets.some((set) => set.id === setId),
  );
  if (index < 0) return state;
  const exercise = state.exercises[index]!;
  const loggedSets = exercise.loggedSets.filter((set) => set.id !== setId);
  const next = withoutTimer(
    replaceExercise(withRemoved(state, [setId]), index, {
      ...exercise,
      loggedSets,
      possibleDuplicateSetIds: remainingDuplicates(exercise.possibleDuplicateSetIds, loggedSets),
    }),
    exercise.id,
  );
  // War alles erledigt, wird die wieder offene Übung aktuell
  const current = next.exercises[next.currentIndex];
  return current && isExerciseDone(current) ? { ...next, currentIndex: index } : next;
}

/** Wechselt die aufgeklappte Übung (Akkordeon, Übungsliste). */
export function selectExercise(state: WorkoutState, index: number): WorkoutState {
  if (index < 0 || index >= state.exercises.length || index === state.currentIndex) return state;
  return { ...state, currentIndex: index };
}

/** Nächste offene Übung nach `from`, sonst die erste offene davor, sonst `from`. */
export function nextOpen(state: WorkoutState, from: number): number {
  const count = state.exercises.length;
  for (let step = 1; step <= count; step++) {
    const index = (from + step) % count;
    if (!isExerciseDone(state.exercises[index]!)) return index;
  }
  return from;
}

/** Vorige bzw. nächste Übung für Tastatur und Tablet-Liste (ohne Umlauf). */
export function neighbour(state: WorkoutState, direction: 1 | -1): number {
  const index = state.currentIndex + direction;
  return index < 0 || index >= state.exercises.length ? state.currentIndex : index;
}

/** Fortschritt über alle Übungen (FA-WORK-05): fertige gegen geplante Sätze (einseitig Paare, ohne Aufwärmsätze). */
export interface WorkoutProgress {
  readonly done: number;
  readonly total: number;
}

export function progressOf(state: WorkoutState): WorkoutProgress {
  let done = 0;
  let total = 0;
  for (const exercise of state.exercises) {
    // Wie die Person zählt: ohne Aufwärmsätze, einseitig ein Paar als ein Satz
    done += doneCount(exercise);
    total += plannedCount(exercise);
  }
  return { done, total };
}

/** Werte eines Satzes ohne Kennzeichen (für Rückgängig und Korrektur). */
export function pickValues(set: SetValues): SetValues {
  return compact({
    weightKg: set.weightKg,
    reps: set.reps,
    durationSeconds: set.durationSeconds,
    distanceMeters: set.distanceMeters,
    rounds: set.rounds,
    intensityValue: set.intensityValue,
    inclinePercent: set.inclinePercent,
    calories: set.calories,
    heartRate: set.heartRate,
  });
}

/** Zusammenfassung im Sheet „Training beenden“ (FA-WORK-09, Kennzahlen nach `metrics.ts` wie auf dem Server). */
export interface WorkoutSummary {
  readonly durationSeconds: number;
  readonly activeSeconds: number;
  readonly pauseSeconds: number;
  readonly sets: number;
  /** Volumen in kg: Gewicht × Wiederholungen der Sätze mit Gewicht, ohne Aufwärmsätze. */
  readonly volumeKg: number;
  /** Noch offene Übungen und Sätze („Noch offen: 2 Übungen mit 7 Sätzen“). */
  readonly openExercises: number;
  readonly openSets: number;
}

export function summarize(workout: ActiveWorkout, endedAt: string): WorkoutSummary {
  const result = totals(workout.startedAt, endedAt, metricsOf(workout.state.exercises));
  let openExercises = 0;
  let openSets = 0;
  for (const exercise of workout.state.exercises) {
    const open = Math.max(plannedCount(exercise) - doneCount(exercise), 0);
    if (open > 0) {
      openExercises++;
      openSets += open;
    }
  }
  return {
    durationSeconds: result.durationSeconds,
    activeSeconds: result.activeSeconds,
    pauseSeconds: result.pauseSeconds,
    sets: result.setCount,
    volumeKg: result.volumeKg,
    openExercises,
    openSets,
  };
}

/** Übungen des aktiven Trainings für die Rechenregeln (`metrics.ts`), mit Zielsätzen aus dem Plan. */
export function metricsOf(exercises: readonly WorkoutExercise[]): MetricsExercise[] {
  return exercises.map((exercise) => ({
    key: exercise.exerciseId,
    trackingType: exercise.trackingType,
    ...(statusOf(exercise) && statusOf(exercise) !== 'added' ? { status: statusOf(exercise) } : {}),
    // Spontan hinzugefügt (#72): keine Zielsätze aus dem Plan, zählt nicht zur Planerfüllung
    targets: exercise.added ? [] : exercise.targets.map(targetOf),
    sets: exercise.loggedSets.map((set) => ({
      ...pickValues(set),
      id: set.id,
      setType: set.setType,
      ...(set.side ? { side: set.side } : {}),
      // Mit Timer zählt die gemessene Zeit als aktive Zeit, wie auf dem Server (FR-28)
      ...(set.startedAt ? { startedAt: set.startedAt, completedAt: set.completedAt } : {}),
      ...(set.round !== undefined ? { round: set.round } : {}),
      ...(set.partial ? { partial: true } : {}),
    })),
    ...(exercise.groupId ? { group: metricsGroup(exercise) } : {}),
  }));
}

/** Status in der Einheit (#72) wie `ExerciseStatus` auf dem Server; ohne wie geplant. */
export function statusOf(exercise: WorkoutExercise): 'skipped' | 'replaced' | 'added' | undefined {
  if (exercise.skipped) return 'skipped';
  if (exercise.replacedFrom) return 'replaced';
  return exercise.added ? 'added' : undefined;
}

/** Gruppe einer Übung für die Rechenregeln (#70). */
export function metricsGroup(
  exercise: Pick<WorkoutExercise, 'groupId' | 'groupType' | 'groupParams'>,
  prefix = '',
): MetricsGroup {
  return compact({
    id: prefix + exercise.groupId,
    type: exercise.groupType ?? 'superset',
    timeCapSeconds: exercise.groupParams?.timeCapSeconds,
    minutes: exercise.groupParams?.minutes,
  });
}

/** Zielsatz als Momentaufnahme für die Einheit (#67): nur die Werte, die für die Planerfüllung zählen. */
function targetOf(target: SetTemplate): MetricsTarget {
  return compact({
    weightKg: target.weightKg,
    reps: target.reps,
    durationSeconds: target.durationSeconds,
    distanceMeters: target.distanceMeters,
    rounds: target.rounds,
  });
}

/** Zeitpunkt der letzten Eingabe: gemerkte Eingabe, letzter Satz oder der Start. */
export function lastInput(workout: ActiveWorkout): string {
  let latest = workout.startedAt;
  const consider = (value: string | undefined) => {
    if (value && Date.parse(value) > Date.parse(latest)) latest = value;
  };
  consider(workout.state.lastInputAt);
  for (const exercise of workout.state.exercises)
    for (const set of exercise.loggedSets) consider(set.completedAt);
  return latest;
}

/**
 * Vergessenes Ende (FA-RES-01): Liegt die letzte Eingabe mehr als 30 Minuten zurück, schlägt die App das Ende nach
 * der letzten Eingabe vor; sonst `null`.
 */
export function suggestedEnd(workout: ActiveWorkout, now: number): string | null {
  const last = lastInput(workout);
  return now - Date.parse(last) > FORGOTTEN_END_MS ? last : null;
}

/** Gym der Einheit aus dem Training: Gym mit Art, „ohne Gym“ oder (vor #86) nichts. */
function gymOfSession(workout: ActiveWorkout): Record<string, unknown> {
  if (workout.gymId) return { gymId: workout.gymId, gymSource: workout.gymSource ?? 'chosen' };
  if (workout.withoutGym) return { gymId: null, gymSource: 'none' };
  return {};
}

/**
 * Die Einheit beim Beenden, wie `WorkoutSessionSyncHandler` sie anlegt (Übungen und Sätze in `exercises`).
 * `endCorrected` kennzeichnet ein nach FA-RES-01 vorverlegtes Ende.
 */
export function sessionPatch(
  workout: ActiveWorkout,
  endedAt: string,
  endCorrected = false,
): Record<string, unknown> {
  // Eigene Rechnung mitschicken: Der Server ist maßgeblich und zählt Abweichungen (#67)
  const clientMetrics = totals(workout.startedAt, endedAt, metricsOf(workout.state.exercises));
  return {
    activeWorkoutId: workout.id,
    planId: workout.planId,
    planName: workout.planName,
    ...(workout.programDayId ? { programDayId: workout.programDayId } : {}),
    ...(workout.programDayId && workout.plannedFor ? { plannedFor: workout.plannedFor } : {}),
    startedAt: workout.startedAt,
    endedAt,
    // Gym und Art der Bestimmung (#86, FA-GYM-28); Trainings von vor #86 bleiben ohne Angabe
    ...gymOfSession(workout),
    ...(endCorrected ? { endCorrected: true } : {}),
    exercises: workout.state.exercises.map((exercise) =>
      compact({
        id: exercise.id,
        exerciseId: exercise.exerciseId,
        exerciseName: exercise.exerciseName,
        trackingType: exercise.trackingType,
        params: exercise.params,
        groupId: exercise.groupId,
        groupType: exercise.groupType,
        groupParams:
          exercise.groupId && exercise.groupParams && Object.keys(exercise.groupParams).length > 0
            ? exercise.groupParams
            : undefined,
        planExerciseId: exercise.planExerciseId,
        targets:
          exercise.targets.length > 0 && !exercise.added
            ? exercise.targets.map(targetOf)
            : undefined,
        // Überspringen, Ersetzen, Hinzufügen (#72)
        status: statusOf(exercise),
        skipReason: exercise.skipped?.reason,
        skipNote: exercise.skipped?.note,
        ...(statusOf(exercise) === 'replaced'
          ? {
              replacedExerciseId: exercise.replacedFrom?.exerciseId,
              replacedExerciseName: exercise.replacedFrom?.exerciseName,
            }
          : {}),
        sets: exercise.loggedSets.map((set, position) =>
          compact({
            id: set.id,
            position,
            setType: set.setType,
            ...pickValues(set),
            intensityUnit: set.intensityValue === undefined ? undefined : set.intensityUnit,
            side: set.side,
            effort: set.effort,
            note: set.note,
            inputMethod: set.inputMethod,
            startedAt: set.startedAt,
            completedAt: set.completedAt,
            round: set.round,
            partial: set.partial ? true : undefined,
          }),
        ),
      }),
    ),
    // Sprachbefehle nur als Zähler ohne Personenbezug (#74); der Server speichert sie nicht
    clientMetrics: workout.state.voiceStats
      ? {
          ...clientMetrics,
          voiceCommands: workout.state.voiceStats.commands,
          voiceUndone: workout.state.voiceStats.undone,
          voiceNotUnderstood: workout.state.voiceStats.notUnderstood,
          ...(workout.state.voiceStats.basicOnly
            ? { voiceBasicOnly: workout.state.voiceStats.basicOnly }
            : {}),
        }
      : clientMetrics,
  };
}

/**
 * Wechselt die Erfassungsart einer Übung im Training (FA-TYPE-03), nur für dieses Training (die Übernahme als
 * Übungseinstellung folgt mit #71). Ohne erfasste Sätze gilt die neue Art für die ganze Übung; sonst bleiben die
 * erfassten Sätze in ihrer Art stehen und die offenen Zielsätze folgen als neue Übung derselben Übung in der neuen Art
 * (eine Übung der Einheit hat genau eine Art). `unilateral` schaltet Werte je Seite (FA-TYPE-07).
 */
export function changeExerciseType(
  state: WorkoutState,
  index: number,
  type: TrackingType,
  unilateral: boolean,
  newId: string,
): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise) return state;
  const sides = unilateral && TRACKING_SPECS[type].sides;
  if (type === exercise.trackingType && sides === isSided(exercise)) return state;
  // Ein laufender Timer passt nicht mehr zur neuen Art
  state = withoutTimer(state, exercise.id);
  const work = workSets(exercise).length;
  // Ein angefangener einseitiger Satz (nur links erfasst) wird in der bisherigen Art beendet
  const keep = work % 2 === 1 && isSided(exercise) ? work + 1 : work;
  const open = exercise.targets.slice(keep);
  const shaped = (targets: readonly SetTemplate[]) => {
    const converted = convertSets(targets, type);
    return isUnilateral(converted) === sides ? converted : withSides(converted, sides);
  };
  const params = { ...(exercise.params ?? {}) };
  if (!TRACKING_SPECS[type].phaseIntensity) delete params[REST_INTENSITY_PARAM];
  const base: WorkoutExercise = {
    ...exercise,
    trackingType: type,
    params: Object.keys(params).length > 0 ? params : undefined,
    previous: type === exercise.trackingType ? exercise.previous : [],
    carry: undefined,
    draft: undefined,
    mark: undefined,
    timerMode: undefined,
    intervalRest: undefined,
  };
  if (exercise.loggedSets.length === 0)
    return replaceExercise(state, index, {
      ...base,
      targets: shaped(exercise.targets.length > 0 ? exercise.targets : []),
    });
  const exercises = state.exercises.slice();
  exercises[index] = compact({
    ...exercise,
    targets: exercise.targets.slice(0, keep),
    ...(keep > work ? {} : { draft: undefined, mark: undefined }),
  });
  exercises.splice(
    index + 1,
    0,
    compact({
      ...base,
      id: newId,
      targets: shaped(open),
      previous: [],
      loggedSets: [],
    }),
  );
  return { ...state, exercises, currentIndex: keep > work ? index : index + 1 };
}

/**
 * Merkt zurückgenommene bzw. gelöschte Sätze (#72), damit sie beim Zusammenführen mit dem Stand eines anderen Geräts
 * nicht zurückkommen; höchstens `MAX_REMOVED_SETS`, die ältesten fallen heraus.
 */
function withRemoved(state: WorkoutState, ids: readonly string[]): WorkoutState {
  if (ids.length === 0) return state;
  const removed = [...new Set([...(state.removedSetIds ?? []), ...ids])];
  return { ...state, removedSetIds: removed.slice(-MAX_REMOVED_SETS) };
}

/**
 * Vielleicht doppelt erfasste Sätze einer Übung (#72): nur solche, die es noch gibt, und nur mit Gegenüber (mindestens
 * zwei); sonst leer.
 */
export function possibleDuplicates(exercise: WorkoutExercise): ReadonlySet<string> {
  return new Set(remainingDuplicates(exercise.possibleDuplicateSetIds, exercise.loggedSets) ?? []);
}

/** „Beide behalten“: Die gekennzeichneten Sätze waren wirklich verschiedene; das Kennzeichen entfällt. */
export function keepDuplicates(state: WorkoutState, index: number): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise?.possibleDuplicateSetIds) return state;
  return replaceExercise(state, index, { ...exercise, possibleDuplicateSetIds: undefined });
}

function remainingDuplicates(
  ids: readonly string[] | undefined,
  sets: readonly LoggedSet[],
): readonly string[] | undefined {
  if (!ids) return undefined;
  const present = new Set(sets.map((set) => set.id));
  const remaining = ids.filter((id) => present.has(id));
  return remaining.length >= 2 ? remaining : undefined;
}

// --- Überspringen, Ersetzen, Hinzufügen (#72, FA-WORK-13) ---

/**
 * Überspringen geht nicht bei AMRAP und EMOM (die Uhr gilt der ganzen Gruppe) und nicht bei einer schon erledigten
 * Übung.
 */
export function canSkip(exercise: WorkoutExercise): boolean {
  return !isRoundFormat(exercise.groupType) && !isExerciseDone(exercise);
}

/**
 * Überspringt eine Übung mit Grund (#72): offene Sätze entfallen, erfasste bleiben. Ein Timer der Übung endet ohne
 * Satz; die nächste offene Übung wird aktuell.
 */
export function skipExercise(
  state: WorkoutState,
  index: number,
  reason: SkipReason,
  note: string | undefined,
  at: string,
): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise || !canSkip(exercise)) return state;
  const text = note?.trim().slice(0, MAX_SKIP_NOTE);
  const skipped = replaceExercise(withoutTimer(state, exercise.id), index, {
    ...exercise,
    skipped: compact({ reason, note: text || undefined, at }),
    draft: undefined,
    mark: undefined,
  });
  return { ...skipped, currentIndex: nextOpen(skipped, index), lastInputAt: at };
}

/** „Doch trainieren“: nimmt das Überspringen zurück, die Übung wird aktuell. */
export function unskipExercise(state: WorkoutState, index: number, at: string): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise?.skipped) return state;
  const restored = replaceExercise(state, index, { ...exercise, skipped: undefined });
  return { ...restored, currentIndex: index, lastInputAt: at };
}

/** Ersetzen geht nicht bei AMRAP und EMOM mit laufender Uhr und nicht bei übersprungenen oder erledigten Übungen. */
export function canReplace(state: WorkoutState, exercise: WorkoutExercise): boolean {
  if (isExerciseDone(exercise)) return false;
  return !(
    isRoundFormat(exercise.groupType) &&
    !!state.roundClock &&
    state.roundClock.groupId === exercise.groupId
  );
}

/** Offene Zielsätze der Übung (ein angefangener einseitiger Satz zählt als offen), wie bei `changeExerciseType`. */
export function openTargets(exercise: WorkoutExercise): {
  readonly keep: number;
  readonly open: readonly SetTemplate[];
} {
  const work = workSets(exercise).length;
  // Ein angefangener einseitiger Satz (nur links erfasst) wird mit der bisherigen Übung beendet
  const keep = work % 2 === 1 && isSided(exercise) ? work + 1 : work;
  return { keep, open: exercise.targets.slice(keep) };
}

/** Die neue Übung beim Ersetzen, vom Dienst aus Bibliothek, Einstellungen und Historie gebaut. */
export type Replacement = Pick<
  WorkoutExercise,
  | 'exerciseId'
  | 'exerciseName'
  | 'trackingType'
  | 'equipment'
  | 'params'
  | 'timerMode'
  | 'targets'
  | 'previous'
  | 'equipmentSettings'
  | 'equipmentSettingsAtStart'
  | 'settingBase'
  | 'weightStep'
>;

/**
 * Ersetzt eine Übung nur für heute (#72): Ohne erfasste Sätze tritt die neue an ihre Stelle (gleiche ID, gleiche
 * Gruppe); sonst bleiben die erfassten Sätze bei der bisherigen, und die neue folgt mit den offenen Zielsätzen. Die
 * ersetzte Übung aus dem Plan bleibt als `replacedFrom` stehen; zurück zur Übung aus dem Plan ist kein Ersatz mehr.
 */
export function substituteExercise(
  state: WorkoutState,
  index: number,
  replacement: Replacement,
  newId: string,
): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise || !canReplace(state, exercise) || replacement.exerciseId === exercise.exerciseId)
    return state;
  state = withoutTimer(state, exercise.id);
  const origin = exercise.replacedFrom ?? {
    exerciseId: exercise.exerciseId,
    exerciseName: exercise.exerciseName,
  };
  const next: WorkoutExercise = compact({
    id: exercise.id,
    groupId: exercise.groupId,
    groupType: exercise.groupType,
    groupParams: exercise.groupParams,
    planExerciseId: exercise.planExerciseId,
    added: exercise.added,
    ...replacement,
    replacedFrom:
      origin.exerciseId === replacement.exerciseId || exercise.added ? undefined : origin,
    loggedSets: [],
  });
  if (exercise.loggedSets.length === 0) {
    const replaced = replaceExercise(state, index, next);
    return { ...replaced, currentIndex: index };
  }
  const { keep } = openTargets(exercise);
  const exercises = state.exercises.slice();
  exercises[index] = compact({
    ...exercise,
    targets: exercise.targets.slice(0, keep),
    draft: undefined,
    mark: undefined,
  });
  exercises.splice(index + 1, 0, { ...next, id: newId });
  return { ...state, exercises, currentIndex: index + 1 };
}

/**
 * Fügt Übungen spontan hinzu (#72): ans Ende der Einheit, der Plan bleibt unverändert. War alles erledigt, wird die
 * erste neue aktuell.
 */
export function addExercises(
  state: WorkoutState,
  added: readonly WorkoutExercise[],
  at: string,
): WorkoutState {
  if (added.length === 0) return state;
  const finished = phaseOf(state) === 'finished';
  const current = state.exercises[state.currentIndex];
  const exercises = [
    ...state.exercises,
    ...added.map((exercise) => compact({ ...exercise, added: true })),
  ];
  const first = state.exercises.length;
  return {
    ...state,
    exercises,
    currentIndex: finished || !current || isExerciseDone(current) ? first : state.currentIndex,
    lastInputAt: at,
  };
}

function mapSet(
  state: WorkoutState,
  setId: string,
  change: (set: LoggedSet) => LoggedSet,
): WorkoutState {
  let changed = false;
  const exercises = state.exercises.map((exercise) => {
    if (!exercise.loggedSets.some((set) => set.id === setId)) return exercise;
    changed = true;
    return {
      ...exercise,
      loggedSets: exercise.loggedSets.map((set) => (set.id === setId ? change(set) : set)),
    };
  });
  return changed ? { ...state, exercises } : state;
}

function replaceExercise(
  state: WorkoutState,
  index: number,
  exercise: WorkoutExercise,
): WorkoutState {
  const exercises = state.exercises.slice();
  exercises[index] = compact(exercise);
  return { ...state, exercises };
}

/** Ohne leere Felder: Der Stand geht als JSON an den Server, `undefined` hätte dort keine Bedeutung. */
function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
