package app.gymprint.account.data;

/** Ziel des Exports; die Registry gibt jedem Beitrag einen Schreiber für seinen Abschnitt. */
public interface UserDataWriter {
    /** Ein Datensatz eines Typs im Abschnitt, z. B. {@code write("plan", dto)}; Records werden als JSON abgelegt. */
    void write(String type, Object record);
}
