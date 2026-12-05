package app.gymprint.sync.service;

/** Konfliktregeln aus docs/02 §3.6; jeder {@link SyncHandler} wählt genau eine. */
public enum ConflictRule {
    /** Je Feld „neuester gewinnt“ nach {@code fieldClock} (aktives Training, Einheiten und Sätze, Ernährung, Einstellungen). */
    FIELD_LATEST_WINS,
    /** Versionsprüfung gegen {@code baseVersion}; getrennte Teile führt der Handler zusammen, sonst Konflikt (Pläne, Programme). */
    VERSION_CHECK,
    /** Nur Anlegen; Änderungen kommen als eigene Objekte. Einheiten nutzen es nicht, weil sie korrigierbar sind (ADR 0038). */
    APPEND_ONLY,
    /** Gemeinschaftsoperationen in Eingangsreihenfolge, ohne Versionsprüfung (Gym-Daten). */
    COMMUNITY,
    /** Nur der Server schreibt, Geräte spiegeln nur; jede Operation wird abgewiesen (Wochenwerte der Statistik, ADR 0050). */
    SERVER_ONLY,
    /**
     * Zähler: Operationen tragen Differenzen statt Werte, der Server addiert sie in Eingangsreihenfolge; die Idempotenz
     * der Warteschlange sorgt dafür, dass jede genau einmal zählt (Wasser der Ernährung, #93, ADR 0066).
     */
    COUNTER,
}
