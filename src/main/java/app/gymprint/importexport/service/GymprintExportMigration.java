package app.gymprint.importexport.service;

import tools.jackson.databind.node.ObjectNode;

/**
 * Hebt Datensätze einer älteren Schemaversion um genau eine Version an (#94, ADR 0067), z. B. von 1 auf 2. Wird
 * {@link app.gymprint.account.data.UserDataExport#SCHEMA_VERSION} erhöht, kommt für die alte Version eine Bean dazu;
 * der Import wendet die Schritte nacheinander auf jeden Datensatz an.
 */
public interface GymprintExportMigration {
    /** Version, von der dieser Schritt anhebt; das Ergebnis hat {@code from() + 1}. */
    int from();

    /** Passt einen Datensatz an Ort und Stelle an. */
    void migrate(String section, String type, ObjectNode record);
}
