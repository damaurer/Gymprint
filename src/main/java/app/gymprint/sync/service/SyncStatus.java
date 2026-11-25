package app.gymprint.sync.service;

/** Ergebnis einer Operation aus Sicht des Clients (#48, ADR 0023). */
public enum SyncStatus {
    /** Angewendet; {@code version} und {@code server} zeigen den neuen Stand, {@code discardedFields} ältere Felder. */
    APPLIED,
    /** Nicht angewendet, weil der Server einen anderen Stand hat; {@code server} zeigt ihn (Versionsprüfung). */
    CONFLICT,
    /** Verworfen, weil das Objekt inzwischen gelöscht ist („Löschen gewinnt“); der Client zeigt das an. */
    DISCARDED,
    /** Abgelehnt mit Problemtyp und Schlüssel; eine Wiederholung bringt dasselbe Ergebnis. */
    REJECTED,
    /** Unerwarteter Fehler; nicht gespeichert, der Client sendet die Operation später erneut. */
    FAILED,
}
