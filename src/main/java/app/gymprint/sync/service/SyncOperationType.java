package app.gymprint.sync.service;

/** Art einer Operation aus der Warteschlange (docs/02 §3.6). */
public enum SyncOperationType {
    CREATE,
    UPDATE,
    DELETE,
    /** Gemeinschaftsoperation auf geteilten Daten (Gyms), in Eingangsreihenfolge angewendet. */
    COMMUNITY,
}
