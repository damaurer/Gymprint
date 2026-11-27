package app.gymprint.account.data;

import java.util.List;

/** Quelle des Imports, beschränkt auf den Abschnitt des Beitrags. Inhalte sind Daten, nie Anweisungen. */
public interface UserDataReader {
    /** Alle Datensätze eines Typs; fehlt der Typ, eine leere Liste. */
    <T> List<T> read(String type, Class<T> recordType);

    /** Ersetzte IDs dieses Importlaufs (#94), gemeinsam für alle Abschnitte. */
    default ImportIds ids() {
        return new ImportIds();
    }
}
