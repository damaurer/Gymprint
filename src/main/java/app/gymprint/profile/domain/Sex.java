package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Geschlecht (FA-FIT-05); fehlt der Wert, heißt das „keine Angabe“. Verlässt das Modul nie als Wert (nur {@link TextVariant}). */
public enum Sex implements WireValue {
    FEMALE,
    MALE,
    DIVERSE;
}
