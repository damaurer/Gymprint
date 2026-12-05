/**
 * Namen im Sync-Protokoll und der lokalen Tabellen (`ActiveWorkoutSyncHandler`, `WorkoutSessionSyncHandler`). Eigene
 * Datei, damit Verweise beim Start (z. B. Löschschutz der Übungen) nicht die Trainingslogik ins main-Bundle ziehen
 * (#278).
 */
export const ACTIVE_WORKOUT_ENTITY = 'active-workout';
export const WORKOUT_SESSION_ENTITY = 'workout-session';
