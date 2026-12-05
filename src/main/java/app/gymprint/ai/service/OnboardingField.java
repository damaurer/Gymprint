package app.gymprint.ai.service;

import app.gymprint.exercise.domain.WireValue;
import java.util.List;

/**
 * Feste Feldliste des Erstgesprächs (#111, docs/02 §3.7.14): Pflicht für den ersten Plan sind Ziel, Erfahrung, Tage und
 * Dauer (FA-ONB-04). {@link #LIMITATIONS} ist eine Gesundheitsangabe (nur mit Einwilligung, FA-ONB-05).
 */
public enum OnboardingField implements WireValue {
    GOAL(true),
    SECONDARY_GOAL(false),
    EXPERIENCE(true),
    TRAINING_YEARS(false),
    DAYS_PER_WEEK(true),
    PREFERRED_DAYS(false),
    SESSION_MINUTES(true),
    GYM(false),
    LOCATION_DETECTION(false),
    LIMITATIONS(false),
    PREFERENCES(false),
    EXCLUSIONS(false),
    AUTO_UPDATE(false),
    NOTES(false);

    /** Pflichtfelder in der Reihenfolge der Fragen. */
    static final List<OnboardingField> REQUIRED = List.of(GOAL, EXPERIENCE, DAYS_PER_WEEK, SESSION_MINUTES);

    /** Optionale Felder, die der Agent je einmal anfragt (FA-ONB-04, FA-ONB-09), in dieser Reihenfolge. */
    static final List<OnboardingField> ASKED = List.of(GYM, LOCATION_DETECTION, LIMITATIONS, PREFERENCES, AUTO_UPDATE);

    private final boolean required;

    OnboardingField(boolean required) {
        this.required = required;
    }

    public boolean required() {
        return required;
    }

    public boolean health() {
        return this == LIMITATIONS;
    }
}
