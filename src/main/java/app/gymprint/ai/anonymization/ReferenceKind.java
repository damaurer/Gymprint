package app.gymprint.ai.anonymization;

import java.util.Arrays;
import java.util.Optional;

/**
 * Arten interner IDs, die als kurzlebige Platzhalter je Lauf an das Modell gehen (#97, docs/02 §3.7.16 „Ersetzen“),
 * z. B. „P1“ für einen Plan oder „U3“ für eine eigene Übung. Globale Übungen behalten ihre Slug-ID und brauchen keinen
 * Platzhalter.
 */
public enum ReferenceKind {
    PLAN('P'),
    /** Eigene Übung der Person. */
    EXERCISE('U'),
    PROGRAM('R'),
    PROGRAM_DAY('T'),
    /** Trainingseinheit. */
    SESSION('E'),
    GYM('G'),
    /** Programmvorschlag. */
    SUGGESTION('V');

    private final char prefix;

    ReferenceKind(char prefix) {
        this.prefix = prefix;
    }

    public char prefix() {
        return prefix;
    }

    static Optional<ReferenceKind> ofPrefix(char prefix) {
        return Arrays.stream(values()).filter(kind -> kind.prefix == prefix).findFirst();
    }
}
