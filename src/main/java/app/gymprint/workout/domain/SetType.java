package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/** Satzart (FA-LOG-05); Aufwärmsätze zählen nicht in Volumen und Bestleistungen. */
public enum SetType implements WireValue {
    NORMAL, WARMUP, DROP, FAILURE,
}
