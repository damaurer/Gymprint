package app.gymprint.exercise.domain;

/** Schwierigkeit (docs/01 §5); bei Übungen ohne Angabe leer (E-57). */
public enum Difficulty implements WireValue {
    BEGINNER,
    INTERMEDIATE,
    ADVANCED,
    EXPERT,
}
