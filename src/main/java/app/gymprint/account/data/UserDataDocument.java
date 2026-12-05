package app.gymprint.account.data;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Daten einer Person als JSON-Baum: Abschnitt → Typ → Datensätze. Grundlage für Export und Import; #52 legt darauf
 * das Dateiformat mit Schemaversion fest und streamt große Exporte.
 */
public final class UserDataDocument {

    private final JsonMapper json;
    private final Map<String, Map<String, List<JsonNode>>> sections = new LinkedHashMap<>();

    public UserDataDocument(JsonMapper json) {
        this.json = json;
    }

    /** Schreiber für einen Abschnitt. */
    public UserDataWriter writer(String section) {
        return (type, record) -> sections.computeIfAbsent(section, s -> new LinkedHashMap<>()).computeIfAbsent(type, t -> new ArrayList<>()).add(json.valueToTree(record));
    }

    /** Leser für einen Abschnitt. */
    public UserDataReader reader(String section) {
        return new UserDataReader() {
            @Override
            public <T> List<T> read(String type, Class<T> recordType) {
                return records(section, type).stream().map(node -> json.treeToValue(node, recordType)).toList();
            }
        };
    }

    public List<JsonNode> records(String section, String type) {
        return Collections.unmodifiableList(sections.getOrDefault(section, Map.of()).getOrDefault(type, List.of()));
    }

    public Map<String, Map<String, List<JsonNode>>> sections() {
        return Collections.unmodifiableMap(sections);
    }
}
