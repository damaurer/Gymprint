/**
 * Domänenereignisse des Trainings (#64, ADR 0038), zugestellt über die Outbox ({@code app.gymprint.event}). Statistik,
 * Gyms, Programm und Kontrahenten ({@code rival}) hören nur hierauf und lesen keine Trainingsdaten selbst.
 */
package app.gymprint.workout.event;
