package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Status einer Übung in der Einheit (#72, FA-WORK-13): übersprungen, nur heute ersetzt oder spontan hinzugefügt; ohne
 * Status wie geplant. Übersprungene zählen in der Planerfüllung nicht als erfüllt, ersetzte schon (FR-29).
 */
public enum ExerciseStatus implements WireValue {
    SKIPPED, REPLACED, ADDED,
}
