package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/** Seite eines Satzes bei einseitigen Übungen (FA-TYPE-07); leer heißt beide bzw. nicht einseitig. */
public enum SetSide implements WireValue {
    LEFT, RIGHT,
}
