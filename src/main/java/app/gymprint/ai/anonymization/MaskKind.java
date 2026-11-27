package app.gymprint.ai.anonymization;

import app.gymprint.exercise.domain.WireValue;

/** Art einer maskierten Stelle (#97): Ersatztext an den Anbieter und Tag der Kennzahl, nie der Inhalt. */
public enum MaskKind implements WireValue {
    NAME("[Name]"),
    EMAIL("[E-Mail]"),
    PHONE("[Telefon]"),
    ADDRESS("[Adresse]"),
    URL("[URL]"),
    IBAN("[IBAN]"),
    GYM("[Gym]"),
    PROVIDER("[Anbieter]"),
    PLACE("[Ort]"),
    /** Unbekannte interne ID (UUID), die nicht über einen Platzhalter angemeldet wurde. */
    ID("[ID]"),
    /** Absolute Datumsangabe; ersetzt durch eine relative, nur ungültige Reste durch den Ersatztext. */
    DATE("[Datum]");

    private final String mask;

    MaskKind(String mask) {
        this.mask = mask;
    }

    /** Ersatztext an den Anbieter. */
    public String mask() {
        return mask;
    }
}
