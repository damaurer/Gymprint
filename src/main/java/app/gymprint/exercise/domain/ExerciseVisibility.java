package app.gymprint.exercise.domain;

/** Sichtbarkeit: nur für die Person, die sie angelegt hat, oder für alle (FA-EXER-05, FA-EXER-10). */
public enum ExerciseVisibility implements WireValue {
    PRIVATE,
    PUBLIC,
}
