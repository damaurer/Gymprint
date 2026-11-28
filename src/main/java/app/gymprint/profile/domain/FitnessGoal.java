package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Ziel (FA-FIT-02), in API und Datenbank klein mit Unterstrich. */
public enum FitnessGoal implements WireValue {
    STRENGTH,
    HYPERTROPHY,
    FAT_LOSS,
    ENDURANCE,
    GENERAL_FITNESS,
    MOBILITY;
}
