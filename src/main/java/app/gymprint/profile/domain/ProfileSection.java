package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Abschnitte des Fitnessprofils (docs/04 §5.17); Herkunft gilt je Abschnitt. */
public enum ProfileSection implements WireValue {
    GOAL(false),
    EXPERIENCE(false),
    AVAILABILITY(false),
    BODY(true),
    PERFORMANCE(false),
    LIMITATIONS(true),
    PREFERENCES(false),
    NOTES(false);

    private final boolean health;

    ProfileSection(boolean health) {
        this.health = health;
    }

    /** Gesundheitsangaben: Zitate nur mit Einwilligung. */
    public boolean health() {
        return health;
    }
}
