package app.gymprint.account.data;

/**
 * Dateiformat der Datenauskunft (#52, FA-SET-06), zugleich Importformat für #94. Schema:
 * {@code docs/formate/gymprint-export.schema.json}. Aufbau:
 *
 * <pre>{@code
 * { "format": "gymprint-export", "schemaVersion": 1, "exportedAt": "2026-11-26T09:00:00Z",
 *   "sections": { "<abschnitt>": { "<typ>": [ { ... }, ... ] } } }
 * }</pre>
 *
 * Abschnitte und Typen kommen aus den {@link UserDataContributor}; Abschnitte ohne Datensätze fehlen. Der Client
 * erzeugt offline dieselbe Datei aus IndexedDB ({@code frontend/src/app/core/data/user-data-export.ts}).
 */
public final class UserDataExport {

    public static final String FORMAT = "gymprint-export";

    /** Erhöhen, wenn sich ein Abschnitt so ändert, dass ein älterer Import ihn falsch läse. */
    public static final int SCHEMA_VERSION = 1;

    private UserDataExport() {}
}
