package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Textfassung für Reaktionen im Kontrahenten-Modus (docs/02 §3.2): ohne Angabe oder bei „divers“ neutral. */
public enum TextVariant implements WireValue {
    NEUTRAL,
    FEMALE,
    MALE;
}
