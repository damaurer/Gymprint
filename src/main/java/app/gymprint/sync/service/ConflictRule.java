package app.gymprint.sync.service;

/** Konfliktregeln aus docs/02 §3.6; jeder {@link SyncHandler} wählt genau eine. */
public enum ConflictRule {
    /** Je Feld „neuester gewinnt“ nach {@code fieldClock} (aktives Training, Ernährung, Einstellungen). */
    FIELD_LATEST_WINS,
    /** Versionsprüfung gegen {@code baseVersion}; getrennte Teile führt der Handler zusammen, sonst Konflikt (Pläne, Programme). */
    VERSION_CHECK,
    /** Nur Anlegen; Änderungen kommen als eigene Objekte (abgeschlossene Einheiten, Sätze). */
    APPEND_ONLY,
    /** Gemeinschaftsoperationen in Eingangsreihenfolge, ohne Versionsprüfung (Gym-Daten). */
    COMMUNITY,
}
