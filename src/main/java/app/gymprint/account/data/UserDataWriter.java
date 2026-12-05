package app.gymprint.account.data;

/** Ziel des Exports; die Registry gibt jedem Beitrag einen Schreiber für seinen Abschnitt. */
public interface UserDataWriter {
    /**
     * Ein Datensatz eines Typs im Abschnitt, z. B. {@code write("plan", dto)}; Records werden als JSON abgelegt. Alle
     * Datensätze eines Typs kommen nacheinander, weil der Export sie direkt als ein Feld streamt (#52).
     */
    void write(String type, Object record);
}
