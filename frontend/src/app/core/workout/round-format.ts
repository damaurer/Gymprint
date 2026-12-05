import type { SetTemplate } from '../plans/plan';
import { TRACKING_SPECS } from '../plans/set-fields';
import {
  type ActiveSet,
  type GroupRange,
  type LoggedSet,
  type RoundClock,
  type SetValues,
  type WorkoutExercise,
  type WorkoutState,
  groupById,
  groupRange,
  isRoundFormat,
  isSided,
  nextOpen,
  phaseOf,
  prefill,
  startRest,
} from './workout';

/**
 * AMRAP und EMOM im Training (#70, FA-TYPE-10, ADR 0043). Die Gruppe läuft auf einer Uhr (`state.roundClock`, nur
 * Zeitstempel wie Pause und Timer): AMRAP zählt Runden mit „Runde fertig“ und erfasst am Ende die Wiederholungen der
 * angefangenen Runde, EMOM gibt jede Minute der nächsten Übung der Gruppe und erfasst sie je Minute. Runde, Minute und
 * Ende ergeben sich nach einem Neuladen oder auf einem anderen Gerät immer aus der Uhr und den erfassten Sätzen.
 */

const MINUTE_MS = 60_000;

/** Länge des Zeitfensters in Sekunden: AMRAP das Zeitfenster, EMOM die Minuten. */
export function clockSeconds(group: GroupRange): number {
  return group.type === 'amrap'
    ? Math.max(group.params.timeCapSeconds ?? 0, 0)
    : Math.max(group.params.minutes ?? 0, 0) * 60;
}

/** Stand der Uhr einer Gruppe zu einem Zeitpunkt. */
export interface RoundPosition {
  readonly group: GroupRange;
  readonly clock: RoundClock;
  readonly elapsedMs: number;
  readonly remainingMs: number;
  /** Zeitfenster abgelaufen oder vorzeitig beendet. */
  readonly ended: boolean;
  /** Zeitpunkt (ms seit Epoche), an dem das Zeitfenster endet bzw. endete. */
  readonly endsAt: number;
  /** EMOM: laufende Minute (1-basiert, nach dem Ende die letzte). */
  readonly minute: number;
  /** EMOM: Restzeit der laufenden Minute. */
  readonly minuteRemainingMs: number;
}

/** Uhr der Gruppe dieser Übung; `null`, wenn sie nicht läuft. */
export function roundClockOf(state: WorkoutState, index: number): RoundClock | null {
  const exercise = state.exercises[index];
  const clock = state.roundClock;
  return clock && exercise?.groupId === clock.groupId ? clock : null;
}

export function roundPosition(state: WorkoutState, now: number): RoundPosition | null {
  const clock = state.roundClock;
  const group = clock ? groupById(state, clock.groupId) : null;
  if (!clock || !group) return null;
  const started = Date.parse(clock.startedAt);
  const planned = started + clockSeconds(group) * 1000;
  const endsAt = clock.endedAt ? Math.min(Date.parse(clock.endedAt), planned) : planned;
  const at = Math.min(now, endsAt);
  const elapsedMs = Math.max(0, at - started);
  const minutes = Math.max(group.params.minutes ?? 1, 1);
  const minuteIndex = Math.min(Math.floor(elapsedMs / MINUTE_MS), minutes - 1);
  return {
    group,
    clock,
    elapsedMs,
    remainingMs: Math.max(0, endsAt - at),
    ended: now >= endsAt,
    endsAt,
    minute: minuteIndex + 1,
    minuteRemainingMs: Math.max(
      0,
      Math.min((minuteIndex + 1) * MINUTE_MS, endsAt - started) - elapsedMs,
    ),
  };
}

/** „Start“ einer AMRAP- bzw. EMOM-Gruppe: Die Uhr läuft ab jetzt, eine laufende Pause endet. */
export function startRoundClock(state: WorkoutState, index: number, at: string): WorkoutState {
  const group = groupRange(state, index);
  const exercise = state.exercises[index];
  if (!group || !exercise || !isRoundFormat(group.type) || exercise.groupDone) return state;
  if (state.roundClock || state.timer || clockSeconds(group) <= 0) return state;
  const next: WorkoutState = { ...state, currentIndex: group.start, lastInputAt: at };
  delete (next as { rest?: unknown }).rest;
  return { ...next, roundClock: { groupId: group.groupId, startedAt: at } };
}

/** „Vorzeitig beenden“: Das Zeitfenster endet jetzt (AMRAP fragt danach die angefangene Runde ab). */
export function endRoundClock(state: WorkoutState, at: string): WorkoutState {
  const clock = state.roundClock;
  const position = roundPosition(state, Date.parse(at));
  if (!clock || !position || position.ended) return state;
  return { ...state, roundClock: { ...clock, endedAt: at }, lastInputAt: at };
}

/** Abgeschlossene Runden eines AMRAP (Runden der erfassten Sätze ohne angefangene Runde). */
export function completedRounds(state: WorkoutState, group: GroupRange): number {
  const rounds = new Set<number>();
  for (const exercise of state.exercises.slice(group.start, group.end))
    for (const set of exercise.loggedSets)
      if (set.round !== undefined && !set.partial && set.setType !== 'warmup')
        rounds.add(set.round);
  return rounds.size === 0 ? 0 : Math.max(...rounds);
}

/** Werte, die eine Übung in einer Runde bzw. Minute erfasst: im Training geändert, Ziel, zuletzt erreicht. */
function roundValues(exercise: WorkoutExercise, targetIndex: number): SetValues {
  return prefill(exercise.trackingType, {
    draft: exercise.draft,
    carry: exercise.carry,
    target: exercise.targets[targetIndex],
    previous: exercise.previous[targetIndex],
  });
}

function loggedSet(
  id: string,
  exercise: WorkoutExercise,
  values: SetValues,
  target: SetTemplate | undefined,
  round: number,
  completedAt: string,
  extra: Partial<LoggedSet> = {},
): LoggedSet {
  const set: Record<string, unknown> = {
    id,
    ...values,
    setType: 'normal',
    inputMethod: 'tap',
    completedAt,
    round,
    ...extra,
  };
  if (values.intensityValue !== undefined) set['intensityUnit'] = target?.intensityUnit ?? 'level';
  for (const key of Object.keys(set)) if (set[key] === undefined) delete set[key];
  return set as unknown as LoggedSet;
}

/** Ergebnis von „Runde fertig“ bzw. „Minute erfasst“. */
export interface RoundCompletion {
  readonly state: WorkoutState;
  /** Runde (AMRAP) bzw. Minute (EMOM). */
  readonly round: number;
  readonly sets: readonly LoggedSet[];
}

/**
 * AMRAP „Runde fertig“: erfasst für jede Übung der Gruppe einen Satz (einseitig ein Paar) mit dem Ziel je Runde bzw.
 * den im Training geänderten Werten. Nur solange die Uhr läuft.
 */
export function completeRound(
  state: WorkoutState,
  at: string,
  newId: () => string = () => crypto.randomUUID(),
): RoundCompletion | null {
  const position = roundPosition(state, Date.parse(at));
  if (!position || position.ended || position.group.type !== 'amrap') return null;
  const { group } = position;
  const round = completedRounds(state, group) + 1;
  const sets: LoggedSet[] = [];
  const exercises = state.exercises.map((exercise, index) => {
    if (index < group.start || index >= group.end) return exercise;
    const added: LoggedSet[] = isSided(exercise)
      ? (['left', 'right'] as const).map((side, offset) =>
          loggedSet(
            newId(),
            exercise,
            roundValues(exercise, offset),
            exercise.targets[offset],
            round,
            at,
            { side },
          ),
        )
      : [loggedSet(newId(), exercise, roundValues(exercise, 0), exercise.targets[0], round, at)];
    sets.push(...added);
    return carryOver({ ...exercise, loggedSets: [...exercise.loggedSets, ...added] }, exercise);
  });
  return { state: { ...state, exercises, lastInputAt: at }, round, sets };
}

/** Geänderte Werte gelten für die folgenden Runden bzw. Minuten (FR-26). */
function carryOver(updated: WorkoutExercise, before: WorkoutExercise): WorkoutExercise {
  const next: WorkoutExercise = {
    ...updated,
    carry: before.draft ? { ...before.carry, ...before.draft } : before.carry,
  };
  delete (next as { draft?: unknown }).draft;
  delete (next as { mark?: unknown }).mark;
  if (!next.carry) delete (next as { carry?: unknown }).carry;
  return next;
}

/**
 * EMOM: Index der Übung der laufenden Minute und der Zielsatz dieser Minute in ihr. Einseitig ist eine Minute ein Paar
 * links/rechts (`groupTargets`), `targetIndex` ist dann der linke Satz des Paars.
 */
export function minuteTask(
  state: WorkoutState,
  position: RoundPosition,
): { readonly index: number; readonly targetIndex: number } {
  const size = position.group.end - position.group.start;
  const index = position.group.start + ((position.minute - 1) % size);
  const unit = Math.floor((position.minute - 1) / size);
  return { index, targetIndex: isSided(state.exercises[index]!) ? unit * 2 : unit };
}

/** EMOM: Die laufende Minute ist schon erfasst. */
export function minuteLogged(state: WorkoutState, position: RoundPosition): boolean {
  return state.exercises
    .slice(position.group.start, position.group.end)
    .some((exercise) => exercise.loggedSets.some((set) => set.round === position.minute));
}

/**
 * EMOM: der Satz der laufenden Minute als aktiver Satz (Werte zum Anpassen), solange die Minute noch nicht erfasst
 * ist; sonst `null` (der Rest der Minute ist Pause).
 */
export function minuteActive(state: WorkoutState, now: number): ActiveSet | null {
  const position = roundPosition(state, now);
  if (!position || position.ended || position.group.type !== 'emom') return null;
  if (minuteLogged(state, position)) return null;
  const { index, targetIndex } = minuteTask(state, position);
  const exercise = state.exercises[index]!;
  return {
    exerciseIndex: index,
    setIndex: targetIndex,
    number: position.minute,
    target: exercise.targets[targetIndex],
    values: roundValues(exercise, targetIndex),
    setType: 'normal',
  };
}

/**
 * EMOM „Minute erfasst“: ein Satz der Übung dieser Minute mit ihren (angepassten) Werten, einseitig ein Paar links/rechts
 * wie „Runde fertig“ im AMRAP.
 */
export function completeMinute(
  state: WorkoutState,
  at: string,
  newId: string | (() => string) = () => crypto.randomUUID(),
): RoundCompletion | null {
  const now = Date.parse(at);
  const active = minuteActive(state, now);
  const position = roundPosition(state, now);
  if (!active || !position) return null;
  const exercise = state.exercises[active.exerciseIndex]!;
  const ids = typeof newId === 'string' ? [newId] : [];
  const nextId = () => ids.shift() ?? (typeof newId === 'string' ? crypto.randomUUID() : newId());
  const sets: LoggedSet[] = isSided(exercise)
    ? (['left', 'right'] as const).map((side, offset) =>
        loggedSet(
          nextId(),
          exercise,
          offset === 0 ? active.values : roundValues(exercise, active.setIndex + 1),
          exercise.targets[active.setIndex + offset],
          position.minute,
          at,
          { side },
        ),
      )
    : [loggedSet(nextId(), exercise, active.values, active.target, position.minute, at)];
  const exercises = state.exercises.slice();
  exercises[active.exerciseIndex] = carryOver(
    { ...exercise, loggedSets: [...exercise.loggedSets, ...sets] },
    exercise,
  );
  return {
    state: { ...state, exercises, currentIndex: active.exerciseIndex, lastInputAt: at },
    round: position.minute,
    sets,
  };
}

/** AMRAP nach dem Ende: Übungen, die Wiederholungen erfassen, für „Wiederholungen der angefangenen Runde“. */
export function partialMembers(state: WorkoutState, group: GroupRange): number[] {
  const result: number[] = [];
  for (let index = group.start; index < group.end; index++)
    if (TRACKING_SPECS[state.exercises[index]!.trackingType].fields.includes('reps'))
      result.push(index);
  return result;
}

/** AMRAP: Wiederholungen der angefangenen Runde für eine Übung (nach dem Ende, vor dem Speichern). */
export function setPartialReps(
  state: WorkoutState,
  exerciseId: string,
  reps: number,
): WorkoutState {
  const clock = state.roundClock;
  if (!clock) return state;
  const partialReps = { ...clock.partialReps };
  if (reps > 0) partialReps[exerciseId] = Math.round(reps);
  else delete partialReps[exerciseId];
  const next: RoundClock = { ...clock, partialReps };
  if (Object.keys(partialReps).length === 0) delete (next as { partialReps?: unknown }).partialReps;
  return { ...state, roundClock: next };
}

/**
 * Schließt das Zeitfenster ab („Ergebnis speichern“ im AMRAP, Ende des EMOM): AMRAP erfasst die Wiederholungen der
 * angefangenen Runde als eigene Sätze (`partial`), alle Übungen der Gruppe sind fertig, die Pause nach der Gruppe
 * beginnt (außer nach dem letzten Satz des Trainings) und die nächste offene Übung wird aktuell. `at` ist der
 * Abschluss; die Pause beginnt mit dem Ende des Zeitfensters, wenn es beim Nachholen schon zurückliegt.
 */
export function finishRoundFormat(
  state: WorkoutState,
  at: string,
  newId: () => string = () => crypto.randomUUID(),
): { readonly state: WorkoutState; readonly restSeconds: number } | null {
  const position = roundPosition(state, Date.parse(at));
  if (!position) return null;
  const { group, clock } = position;
  const ended = new Date(position.endsAt).toISOString();
  const round = completedRounds(state, group) + 1;
  const exercises = state.exercises.map((exercise, index) => {
    if (index < group.start || index >= group.end) return exercise;
    const reps = group.type === 'amrap' ? (clock.partialReps?.[exercise.id] ?? 0) : 0;
    const added =
      reps > 0
        ? [
            loggedSet(
              newId(),
              exercise,
              { ...roundValues(exercise, 0), reps },
              exercise.targets[0],
              round,
              ended,
              { partial: true },
            ),
          ]
        : [];
    const next: WorkoutExercise = {
      ...exercise,
      loggedSets: [...exercise.loggedSets, ...added],
      groupDone: true,
    };
    delete (next as { draft?: unknown }).draft;
    delete (next as { mark?: unknown }).mark;
    return next;
  });
  let next: WorkoutState = { ...state, exercises, lastInputAt: at };
  delete (next as { roundClock?: unknown }).roundClock;
  delete (next as { rest?: unknown }).rest;
  next = { ...next, currentIndex: nextOpen(next, group.end - 1) };
  const seconds = Math.max(0, Math.round(group.params.restAfterSeconds ?? 0));
  const restSeconds = phaseOf(next) === 'finished' ? 0 : seconds;
  // Die Pause beginnt mit dem Ende des Zeitfensters (auch, wenn erst später gespeichert wird)
  const restAt = Date.parse(at) - position.endsAt > 0 ? ended : at;
  if (restSeconds > 0 && Date.parse(restAt) + restSeconds * 1000 > Date.parse(at))
    next = { ...next, rest: startRest(restAt, restSeconds) };
  return { state: next, restSeconds };
}
