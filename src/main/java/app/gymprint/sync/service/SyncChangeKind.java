package app.gymprint.sync.service;

/** Art einer Änderung in der Änderungsfolge ({@code sync_change.kind}). */
public enum SyncChangeKind {
    CREATED,
    UPDATED,
    DELETED,
}
