package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Herkunft einer Einheit (#94): im Training erfasst oder aus einer Sicherung importiert. Importierte Einheiten lösen
 * weder Ereignisse noch Mitteilungen aus (FA-RIVAL-10); der Kontrahenten-Modus (#115 ff.) zählt nur erfasste.
 */
public enum SessionOrigin implements WireValue {
    RECORDED,
    IMPORTED,
}
