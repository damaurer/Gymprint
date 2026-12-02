import type { LocalRecord } from './local-db';

/**
 * Wiederherstellung der Datenbank (#125, docs/03 B7, ADR 0098). Der Server meldet mit jeder Seite der Änderungsfolge
 * und in der Erstbefüllung seine Sync-Epoche (die ID der letzten Wiederherstellung). Ändert sie sich, oder ist der
 * Stand des Geräts älter als die aufbewahrte Änderungsfolge (410 `sync-changes-expired`), gilt:
 *
 * 1. die Warteschlange senden (wie immer),
 * 2. abgeschlossene Einheiten der letzten 24 Stunden erneut als `CREATE` senden; der Server hängt nur an, was ihm
 *    fehlt (FR-02), vorhandene bleiben unverändert; ein laufendes Training dieses Geräts ebenso (ein `CREATE` auf ein
 *    vorhandenes gilt als Änderung), sonst ginge es mit dem Neuladen verloren,
 * 3. alles neu laden (Erstbefüllung).
 */

/** Schlüssel in `meta`: zuletzt bekannte Epoche des Servers. */
export const SYNC_EPOCH_KEY = 'syncEpoch';

/** So weit zurück sendet das Gerät abgeschlossene Einheiten nach einer Wiederherstellung erneut. */
export const RESEND_WINDOW_MS = 24 * 60 * 60_000;

/** Einheiten (`WORKOUT_SESSION_ENTITY`); hier als Text, damit `core/offline` nicht von `core/workout` abhängt. */
export const RESEND_ENTITY = 'workout-session';

/** Laufendes Training (`ACTIVE_WORKOUT_ENTITY`). */
export const RESEND_ACTIVE_ENTITY = 'active-workout';

/** Felder des laufenden Trainings (wie `ActiveWorkoutSyncHandler.FIELDS`). */
const ACTIVE_FIELDS = [
  'startedAt',
  'planId',
  'planName',
  'state',
  'expandedExerciseId',
  'deviceId',
  'gymId',
  'withoutGym',
  'gymSource',
  'programDayId',
  'plannedFor',
] as const;

/** Felder, die eine Einheit beim Anlegen annimmt; Kennzahlen rechnet der Server neu. */
const CREATE_FIELDS = [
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
  'exercises',
] as const;

/** Schlüssel einer Übung beim Anlegen (wie `WorkoutCodec.EXERCISE_KEYS`); der Spiegel kennt weitere. */
const EXERCISE_KEYS = new Set([
  'id',
  'exerciseId',
  'exerciseName',
  'trackingType',
  'params',
  'groupId',
  'groupType',
  'groupParams',
  'planExerciseId',
  'targets',
  'sets',
  'status',
  'skipReason',
  'skipNote',
  'replacedExerciseId',
  'replacedExerciseName',
]);

/** Schlüssel eines Satzes beim Anlegen (wie `WorkoutCodec.SET_FIELDS` plus `id`); ohne `sessionExerciseId`. */
const SET_KEYS = new Set([
  'id',
  'position',
  'setType',
  'weightKg',
  'reps',
  'durationSeconds',
  'distanceMeters',
  'rounds',
  'intensityValue',
  'intensityUnit',
  'side',
  'effort',
  'note',
  'inputMethod',
  'startedAt',
  'completedAt',
  'calories',
  'heartRate',
  'inclinePercent',
  'round',
  'partial',
]);

function pick(value: unknown, keys: ReadonlySet<string>): Record<string, unknown> {
  if (typeof value !== 'object' || value === null) return {};
  return Object.fromEntries(Object.entries(value).filter(([key]) => keys.has(key)));
}

/** Übungen und Sätze aus dem Spiegel in der Form, die der Server beim Anlegen annimmt. */
function exercisesForCreate(value: unknown): unknown {
  if (!Array.isArray(value)) return value;
  return value.map((exercise: unknown) => {
    const picked = pick(exercise, EXERCISE_KEYS);
    if (Array.isArray(picked['sets']))
      picked['sets'] = picked['sets'].map((set: unknown) => pick(set, SET_KEYS));
    return picked;
  });
}

/** Die Epoche hat gewechselt; nur `undefined` auf einer Seite (älterer Server) oder im Gerät zählt nicht. */
export function epochChanged(known: unknown, reported: string | undefined): boolean {
  return typeof known === 'string' && reported !== undefined && known !== reported;
}

export interface ResendOperation {
  idempotencyKey: string;
  entity: string;
  id: string;
  op: 'CREATE';
  patch: Record<string, unknown>;
  clientTs: string;
}

/**
 * Einheiten, die seit `now - 24 h` endeten, als `CREATE` mit neuem Idempotenzschlüssel; der alte Schlüssel kann mit
 * der Wiederherstellung verloren sein oder ein Ergebnis von vor ihr liefern.
 */
export function resendOperations(
  sessions: readonly LocalRecord[],
  now: Date,
  newKey: () => string,
): ResendOperation[] {
  const since = now.getTime() - RESEND_WINDOW_MS;
  return sessions
    .filter((session) => {
      const ended = typeof session['endedAt'] === 'string' ? Date.parse(session['endedAt']) : NaN;
      return !Number.isNaN(ended) && ended >= since && typeof session['startedAt'] === 'string';
    })
    .map((session) => ({
      idempotencyKey: newKey(),
      entity: RESEND_ENTITY,
      id: session.id,
      op: 'CREATE' as const,
      patch: Object.fromEntries(
        CREATE_FIELDS.filter(
          (field) => session[field] !== undefined && session[field] !== null,
        ).map((field) => [
          field,
          field === 'exercises' ? exercisesForCreate(session[field]) : session[field],
        ]),
      ),
      clientTs: now.toISOString(),
    }));
}

/**
 * Laufende Trainings dieses Geräts als `CREATE`; Trainings anderer Geräte bleiben deren Sache (erfasst wird nur auf
 * dem Gerät aus `deviceId`, ADR 0045).
 */
export function resendActiveOperations(
  workouts: readonly LocalRecord[],
  deviceId: string,
  now: Date,
  newKey: () => string,
): ResendOperation[] {
  return workouts
    .filter((workout) => !workout['deviceId'] || workout['deviceId'] === deviceId)
    .filter((workout) => typeof workout['startedAt'] === 'string')
    .map((workout) => ({
      idempotencyKey: newKey(),
      entity: RESEND_ACTIVE_ENTITY,
      id: workout.id,
      op: 'CREATE' as const,
      patch: Object.fromEntries(
        ACTIVE_FIELDS.filter(
          (field) => workout[field] !== undefined && workout[field] !== null,
        ).map((field) => [field, workout[field]]),
      ),
      clientTs: now.toISOString(),
    }));
}
