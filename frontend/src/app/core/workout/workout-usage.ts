import type { LocalExportSection } from '../data/user-data-export';
import type { LocalExerciseUsage } from '../exercises/own-exercise';
import type { LocalRecord } from '../offline/local-db';
import { WEEKLY_STAT_ENTITY } from '../statistics/statistics';
import { ACTIVE_WORKOUT_ENTITY, WORKOUT_SESSION_ENTITY } from './workout-entities';

/** Planname, sonst Startdatum (UTC) wie `WorkoutStore.sessionLabelsUsing` auf dem Server. */
function label(record: LocalRecord): string {
  const plan = record['planName'];
  return typeof plan === 'string' && plan ? plan : String(record['startedAt'] ?? '').slice(0, 10);
}

function mentions(value: unknown, exerciseId: string): boolean {
  return (
    Array.isArray(value) &&
    value.some((item) => (item as { exerciseId?: unknown }).exerciseId === exerciseId)
  );
}

/**
 * Löschschutz im Client (FA-EXER-06): Einheiten und das aktive Training, die die Übung enthalten, wie
 * `WorkoutExerciseUsage` auf dem Server (Bereich `workouts`).
 */
export const workoutExerciseUsage: LocalExerciseUsage = {
  async uses(db, exerciseId) {
    const names = new Set<string>();
    for (const session of await db.records(WORKOUT_SESSION_ENTITY).toArray())
      if (mentions(session['exercises'], exerciseId)) names.add(label(session));
    for (const workout of await db.records(ACTIVE_WORKOUT_ENTITY).toArray()) {
      const state = workout['state'] as { exercises?: unknown } | undefined;
      if (mentions(state?.exercises, exerciseId)) names.add(label(workout));
    }
    const sorted = [...names].sort((a, b) => a.localeCompare(b));
    return sorted.length === 0 ? [] : [{ area: 'workouts', names: sorted }];
  },
};

/** Felder einer Einheit wie `WorkoutSessionSyncHandler.stateOf`; Kennzahlen kennt erst der Server. */
const SESSION_FIELDS = [
  'planId',
  'planName',
  'startedAt',
  'endedAt',
  'endCorrected',
  'rating',
  'note',
  'programDayId',
  'plannedFor',
  'gymId',
  'gymSource',
  'durationSeconds',
  'activeSeconds',
  'pauseSeconds',
  'setCount',
  'volumeKg',
  'workSeconds',
  'distanceMeters',
  'planFulfillmentPercent',
  'personalRecordCount',
  'personalRecords',
  'revisedAt',
  'exercises',
] as const;

/** Wie `WeeklyStatsService.stateOf` (Export des Servers). */
const WEEKLY_STAT_FIELDS = [
  'weekStart',
  'zone',
  'weekStartDay',
  'rulesVersion',
  'sessionCount',
  'plannedCount',
  'durationSeconds',
  'strengthSeconds',
  'intervalSeconds',
  'enduranceSeconds',
  'activeSeconds',
  'setCount',
  'volumeKg',
  'distanceMeters',
  'personalRecordCount',
  'planFulfillmentSum',
  'planFulfillmentCount',
  'muscleGroups',
] as const;

const ACTIVE_FIELDS = [
  'startedAt',
  'planId',
  'planName',
  'state',
  'expandedExerciseId',
  'deviceId',
  'gymId',
  'withoutGym',
] as const;

function pick(record: LocalRecord, fields: readonly string[]): Record<string, unknown> {
  return {
    id: record.id,
    ...Object.fromEntries(fields.map((field) => [field, record[field] ?? null])),
  };
}

/**
 * Trainings im Export ohne Server (#52): Abschnitt `workouts` wie `WorkoutDataContributor` mit `activeWorkout` und
 * `session` (nach Start sortiert) sowie den gespiegelten Wochenwerten `weeklyStat` (#77, nach Wochenbeginn). Kennzahlen
 * nicht übertragener Einheiten fehlen (`null`), weil nur der Server sie berechnet (ADR 0038); ihre Wochen zeigen den
 * Stand vor der Einheit.
 */
export const workoutExportSection: LocalExportSection = {
  section: 'workouts',
  // Bestleistungen rechnet nur der Server (ADR 0040); das Gerät führt keinen Spiegel davon.
  mirrored: ['personalRecord'],
  async build(db): Promise<Record<string, unknown[]>> {
    const result: Record<string, unknown[]> = {};
    const active = await db.records(ACTIVE_WORKOUT_ENTITY).toArray();
    if (active.length > 0)
      result['activeWorkout'] = active.map((record) => pick(record, ACTIVE_FIELDS));
    const sessions = (await db.records(WORKOUT_SESSION_ENTITY).toArray()).sort(
      (a, b) =>
        String(a['startedAt']).localeCompare(String(b['startedAt'])) || a.id.localeCompare(b.id),
    );
    if (sessions.length > 0)
      result['session'] = sessions.map((record) => ({
        ...pick(record, SESSION_FIELDS),
        // Herkunft setzt der Server; eine noch nicht übertragene Einheit ist auf diesem Gerät erfasst
        origin: record['origin'] ?? 'recorded',
      }));
    const weeks = await db.records(WEEKLY_STAT_ENTITY).orderBy('weekStart').toArray();
    if (weeks.length > 0)
      result['weeklyStat'] = weeks.map((record) => pick(record, WEEKLY_STAT_FIELDS));
    return result;
  },
};
