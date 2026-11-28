import { derivedId } from '../exercises/exercise-settings';
import type { LocalRecord } from '../offline/local-db';
import type { Plan, PlanExercise } from '../plans/plan';
import type { OverrideKind, ScheduleDay, ScheduleOverrideInput, ScheduleSession } from './schedule';

/** Namen wie die SyncHandler im Modul `program` (#106, ADR 0079). */
export const PROGRAM_ENTITY = 'training-program';
export const PROGRAM_VERSION_ENTITY = 'program-version';
export const PROGRAM_DAY_ENTITY = 'program-day';
export const SCHEDULE_OVERRIDE_ENTITY = 'schedule-override';
export const PROGRAM_SETTINGS_ENTITY = 'program-settings';
export const TODAY_WORKOUT_ENTITY = 'today-workout';

export interface TrainingProgram {
  readonly id: string;
  readonly name: string;
  readonly status: 'active' | 'ended';
  readonly activeVersionId: string | null;
}

export interface ProgramVersion {
  readonly id: string;
  readonly programId: string;
  readonly number: number;
  /** „2026-10-20“ */
  readonly validFrom: string;
  readonly explanation: string | null;
  readonly split: string | null;
  readonly durationWeeks: number | null;
  readonly endedAt: string | null;
}

export interface ProgramDay {
  readonly id: string;
  readonly versionId: string;
  readonly planId: string | null;
  readonly label: string;
  /** 1 = Montag bis 7 = Sonntag; `null` ohne festen Tag. */
  readonly weekday: number | null;
  readonly position: number;
}

export interface ScheduleOverride extends ScheduleOverrideInput {
  readonly id: string;
}

export interface ProgramSettings {
  readonly id: string;
  readonly autoUpdate: boolean;
  readonly lastDecision: string | null;
  readonly lastDecisionAt: string | null;
}

export interface TodayWorkoutItem {
  readonly planExerciseId: string;
  readonly exerciseId: string;
  readonly sets: number;
  readonly restSeconds: number | null;
}

/** Kürzere Variante nur für heute (`adapt_today_workout`); Plan und Programm bleiben unverändert. */
export interface TodayWorkout {
  readonly id: string;
  readonly planId: string;
  readonly programDayId: string | null;
  readonly date: string;
  readonly budgetMinutes: number;
  readonly estimatedDurationSeconds: number;
  readonly exercises: readonly TodayWorkoutItem[];
}

export function toProgram(record: LocalRecord | undefined): TrainingProgram | null {
  if (!record) return null;
  return {
    id: record.id,
    name: String(record['name'] ?? ''),
    status: record['status'] === 'ended' ? 'ended' : 'active',
    activeVersionId: (record['activeVersionId'] as string | null | undefined) ?? null,
  };
}

export function toVersion(record: LocalRecord | undefined): ProgramVersion | null {
  if (!record) return null;
  return {
    id: record.id,
    programId: String(record['programId'] ?? ''),
    number: Number(record['number'] ?? 1),
    validFrom: String(record['validFrom'] ?? ''),
    explanation: (record['explanation'] as string | null | undefined) ?? null,
    split: (record['split'] as string | null | undefined) ?? null,
    durationWeeks: (record['durationWeeks'] as number | null | undefined) ?? null,
    endedAt: (record['endedAt'] as string | null | undefined) ?? null,
  };
}

export function toDay(record: LocalRecord): ProgramDay {
  const weekday = record['weekday'];
  return {
    id: record.id,
    versionId: String(record['versionId'] ?? ''),
    planId: (record['planId'] as string | null | undefined) ?? null,
    label: String(record['label'] ?? ''),
    weekday: typeof weekday === 'number' && weekday >= 1 && weekday <= 7 ? weekday : null,
    position: Number(record['position'] ?? 0),
  };
}

export function toOverride(record: LocalRecord): ScheduleOverride | null {
  const kind = record['kind'];
  if (kind !== 'moved' && kind !== 'swapped' && kind !== 'skipped') return null;
  if (typeof record['programDayId'] !== 'string' || typeof record['weekStart'] !== 'string')
    return null;
  return {
    id: record.id,
    programDayId: record['programDayId'],
    weekStart: record['weekStart'],
    kind,
    newDate: typeof record['newDate'] === 'string' ? record['newDate'] : null,
  };
}

export function toSettings(record: LocalRecord | undefined): ProgramSettings | null {
  if (!record) return null;
  return {
    id: record.id,
    autoUpdate: record['autoUpdate'] !== false,
    lastDecision: (record['lastDecision'] as string | null | undefined) ?? null,
    lastDecisionAt: (record['lastDecisionAt'] as string | null | undefined) ?? null,
  };
}

export function toTodayWorkout(record: LocalRecord | undefined): TodayWorkout | null {
  if (!record || typeof record['planId'] !== 'string' || typeof record['date'] !== 'string')
    return null;
  return {
    id: record.id,
    planId: record['planId'],
    programDayId: (record['programDayId'] as string | null | undefined) ?? null,
    date: record['date'],
    budgetMinutes: Number(record['budgetMinutes'] ?? 0),
    estimatedDurationSeconds: Number(record['estimatedDurationSeconds'] ?? 0),
    exercises: ((record['exercises'] as TodayWorkoutItem[] | undefined) ?? []).slice(),
  };
}

/** Abgeleitete ID einer Änderung nur für eine Woche, gleich `ProgramIds.scheduleOverride` auf dem Server. */
export function scheduleOverrideId(
  profileId: string,
  programDayId: string,
  weekStart: string,
): Promise<string> {
  return derivedId(`gymprint/schedule-override/${profileId}/${programDayId}/${weekStart}`);
}

/** Tage der Version in Reihenfolge des Programms. */
export function daysOf(days: readonly ProgramDay[], versionId: string | null): ProgramDay[] {
  return days
    .filter((day) => day.versionId === versionId)
    .sort((a, b) => a.position - b.position || a.id.localeCompare(b.id));
}

/** Eingaben für `scheduleWeek` aus den lokalen Datensätzen. */
export function scheduleInputs(
  days: readonly ProgramDay[],
  overrides: readonly ScheduleOverride[],
  sessions: readonly LocalRecord[],
): {
  days: ScheduleDay[];
  overrides: ScheduleOverrideInput[];
  sessions: ScheduleSession[];
} {
  return {
    days: days.map((day) => ({ id: day.id, weekday: day.weekday })),
    overrides: [...overrides],
    sessions: sessions
      .filter((record) => typeof record['endedAt'] === 'string')
      .map((record) => ({
        endedAt: String(record['endedAt']),
        programDayId:
          typeof record['programDayId'] === 'string' ? (record['programDayId'] as string) : null,
      })),
  };
}

/**
 * Änderung nur für die Woche (FA-DAY-03): Ziel `target` ist ein Tag der Woche. Liegt dort schon ein anderer
 * Trainingstag, tauschen beide (`swapped`); sonst wird verschoben (`moved`). Zurück auf den geplanten Tag hebt die
 * Änderung auf (`null`).
 */
export interface WeekMove {
  readonly dayId: string;
  readonly kind: OverrideKind;
  readonly newDate: string | null;
}

export function planWeekMove(
  dayId: string,
  target: string,
  originalDate: string | null,
  plannedDates: Readonly<Record<string, string>>,
): { own: WeekMove | null; other: WeekMove | null; otherId: string | null } {
  const occupant = Object.entries(plannedDates).find(
    ([id, date]) => id !== dayId && date === target,
  )?.[0];
  const ownDate = plannedDates[dayId] ?? originalDate;
  const own: WeekMove | null =
    target === originalDate
      ? null
      : { dayId, kind: occupant ? 'swapped' : 'moved', newDate: target };
  if (!occupant) return { own, other: null, otherId: null };
  return {
    own,
    other: ownDate ? { dayId: occupant, kind: 'swapped', newDate: ownDate } : null,
    otherId: occupant,
  };
}

/** Datum des Wochentags `weekday` in der Woche ab `weekStart` (beide „2026-11-23“ bzw. 1 bis 7). */
export function dateInWeek(weekStart: string, weekday: number, firstWeekday: number): string {
  const offset = (((weekday - firstWeekday) % 7) + 7) % 7;
  const day = new Date(`${weekStart}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() + offset);
  return day.toISOString().slice(0, 10);
}

/** Wochentag 1 bis 7 (Montag = 1) eines Datums „2026-11-24“. */
export function weekdayOf(date: string): number {
  const day = new Date(`${date}T00:00:00Z`).getUTCDay();
  return day === 0 ? 7 : day;
}

/**
 * Plan in der Fassung nur für heute: Übungen in der Reihenfolge der Variante, Sätze gekürzt, längere Pausen auf die
 * gekürzte Pause. Übungen, die der Plan nicht mehr hat, fallen weg; der gespeicherte Plan bleibt unverändert.
 */
export function applyTodayVariant(plan: Plan, variant: TodayWorkout): Plan {
  const byId = new Map(plan.exercises.map((exercise) => [exercise.id, exercise]));
  const exercises: PlanExercise[] = [];
  for (const item of variant.exercises) {
    const exercise = byId.get(item.planExerciseId);
    if (!exercise) continue;
    const sets = exercise.sets
      .slice(0, Math.max(1, item.sets))
      .map((set) =>
        item.restSeconds !== null && (set.restSeconds ?? 0) > item.restSeconds
          ? { ...set, restSeconds: item.restSeconds }
          : set,
      );
    exercises.push({ ...exercise, sets });
  }
  return exercises.length === 0 ? plan : { ...plan, exercises };
}
