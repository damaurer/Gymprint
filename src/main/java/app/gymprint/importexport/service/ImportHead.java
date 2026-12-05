package app.gymprint.importexport.service;

import java.util.Map;
import java.util.Set;

/**
 * Kopfdaten einer Datei für die Formaterkennung (#94): die einfachen Werte auf oberster Ebene (Text, Zahl, Wahrheitswert,
 * als Text) und die Namen aller Felder dort. Inhalte darunter liest die Erkennung nicht.
 */
public record ImportHead(Map<String, String> values, Set<String> fields) {
    public ImportHead {
        values = Map.copyOf(values);
        fields = Set.copyOf(fields);
    }
}
