import type { TrackingType } from '../plans/set-fields';

/**
 * Timer des aktiven Satzes für Halten auf Zeit, Intervall und Ausdauer (#69, docs/02 §4.3a). Wie die Pause nur
 * Zeitstempel: Laufzeit, Phase und Runde ergeben sich immer aus Beginn, Unterbrechungen und der Uhr, nie aus gezählten
 * Takten. So stimmen sie nach Bildschirmsperre, im Hintergrund, nach einem Neuladen und auf einem anderen Gerät; ein
 * verpasster Phasenwechsel wird beim Zurückkehren nachgeholt, nicht nachgespielt.
 */

/** Erfassungsarten mit eigenem Timer; die übrigen erfassen nur Werte. */
export const TIMED_TYPES: readonly TrackingType[] = ['hold_time', 'interval', 'endurance'];

export function isTimed(type: TrackingType): boolean {
  return TIMED_TYPES.includes(type);
}

/** Halten auf Zeit: rückwärts bis zur Zielzeit (endet dort) oder vorwärts bis „Stopp“ (FA-TYPE-06). */
export type TimerMode = 'countdown' | 'stopwatch';

export interface SetTimer {
  /** ID der Übung in der Einheit (`WorkoutExercise.id`). */
  readonly exerciseId: string;
  /** ID des Satzes, der beim Abschluss entsteht; fest ab dem Start, damit zwei Geräte denselben Satz anlegen. */
  readonly setId: string;
  /** ISO 8601. */
  readonly startedAt: string;
  /** ISO 8601, solange „Pause“ gedrückt ist (Intervall, Ausdauer). */
  readonly pausedAt?: string;
  /** Summe früherer Unterbrechungen in Millisekunden. */
  readonly pausedMs?: number;
  /** Nur Halten auf Zeit. */
  readonly mode?: TimerMode;
  /** Zielzeit beim Start in Sekunden (Halten rückwärts: Ende; Ausdauer: Hinweis „Ziel erreicht“). */
  readonly targetSeconds?: number;
  /** Ablauf eines Intervalls beim Start. */
  readonly interval?: IntervalPlan;
}

/** Ablauf eines Intervalls (FA-TYPE-04): Arbeitszeit und Pausenzeit je Runde in Sekunden, Rundenzahl. */
export interface IntervalPlan {
  readonly workSeconds: number;
  readonly restSeconds: number;
  readonly rounds: number;
}

export type IntervalPhase = 'work' | 'rest' | 'done';

/** Stand eines Intervalls zu einer Laufzeit. */
export interface IntervalPosition {
  readonly phase: IntervalPhase;
  /** Laufende Runde, 1-basiert; nach dem Ende die letzte. */
  readonly round: number;
  /** Fortlaufender Index der Phase (Arbeit 1 = 0, Pause 1 = 1, Arbeit 2 = 2 …); ändert sich bei jedem Wechsel. */
  readonly phaseIndex: number;
  /** Länge der laufenden Phase in Millisekunden. */
  readonly phaseMs: number;
  /** Restzeit der laufenden Phase in Millisekunden. */
  readonly phaseRemainingMs: number;
  /** Runden mit vollständiger Arbeitsphase. */
  readonly completedRounds: number;
  /** Restzeit des ganzen Intervalls in Millisekunden. */
  readonly totalRemainingMs: number;
}

/** Laufzeit ohne Unterbrechungen in Millisekunden. */
export function timerElapsed(timer: SetTimer, now: number): number {
  const until = timer.pausedAt ? Date.parse(timer.pausedAt) : now;
  return Math.max(0, until - Date.parse(timer.startedAt) - (timer.pausedMs ?? 0));
}

export function isPaused(timer: SetTimer): boolean {
  return timer.pausedAt !== undefined;
}

/** Gesamtlänge eines Intervalls: nach der letzten Arbeitsphase keine Pause. */
export function intervalTotalMs(plan: IntervalPlan): number {
  const rounds = Math.max(plan.rounds, 0);
  if (rounds === 0) return 0;
  return (rounds * plan.workSeconds + (rounds - 1) * Math.max(plan.restSeconds, 0)) * 1000;
}

export function intervalPosition(plan: IntervalPlan, elapsedMs: number): IntervalPosition {
  const work = Math.max(plan.workSeconds, 0) * 1000;
  const rest = Math.max(plan.restSeconds, 0) * 1000;
  const rounds = Math.max(plan.rounds, 0);
  const total = intervalTotalMs(plan);
  if (rounds === 0 || work === 0 || elapsedMs >= total) {
    return {
      phase: 'done',
      round: Math.max(rounds, 1),
      phaseIndex: Math.max(2 * rounds - 1, 0),
      phaseMs: 0,
      phaseRemainingMs: 0,
      completedRounds: rounds,
      totalRemainingMs: 0,
    };
  }
  const cycle = work + rest;
  const index = Math.floor(elapsedMs / cycle);
  const within = elapsedMs - index * cycle;
  const inWork = within < work;
  return {
    phase: inWork ? 'work' : 'rest',
    round: index + 1,
    phaseIndex: 2 * index + (inWork ? 0 : 1),
    phaseMs: inWork ? work : rest,
    phaseRemainingMs: inWork ? work - within : cycle - within,
    completedRounds: inWork ? index : index + 1,
    totalRemainingMs: total - elapsedMs,
  };
}

/**
 * Zeitpunkt (ms seit Epoche), zu dem der Timer von selbst endet: Halten rückwärts an der Zielzeit, Intervall nach der
 * letzten Arbeitsphase. `null` für Stoppuhr, Ausdauer und während einer Unterbrechung.
 */
export function timerDueAt(timer: SetTimer): number | null {
  if (isPaused(timer)) return null;
  const length =
    timer.interval !== undefined
      ? intervalTotalMs(timer.interval)
      : timer.mode === 'countdown' && timer.targetSeconds
        ? timer.targetSeconds * 1000
        : null;
  if (length === null) return null;
  return Date.parse(timer.startedAt) + (timer.pausedMs ?? 0) + length;
}

/** Volle Sekunden einer Laufzeit (eine angefangene Sekunde zählt nicht). */
export function wholeSeconds(ms: number): number {
  return Math.floor(ms / 1000);
}
