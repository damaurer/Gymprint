/**
 * Fachmodul {@code workout}: aktives Training, abgeschlossene Einheiten mit Übungen und Sätzen, Kennzahlen und
 * Domänenereignisse (docs/02 §3.3, #64, ADR 0038).
 *
 * <p>Geschrieben wird nur über die Synchronisation ({@code ActiveWorkoutSyncHandler}, {@code WorkoutSessionSyncHandler},
 * {@code LoggedSetSyncHandler}); der Server ist am Erfassen eines Satzes nicht beteiligt. Andere Module erfahren von
 * Trainings nur über die Ereignisse in {@code app.gymprint.workout.event}. Die Oberfläche folgt ab #65.
 */
package app.gymprint.workout;
