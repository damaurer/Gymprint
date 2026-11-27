package app.gymprint.ai.tool;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.json.JsonMapper;

/** Baut das JSON-Schema eines Werkzeugs (Objekt mit Eigenschaften); normierte Werte kommen aus den Enums. */
public final class ToolSchema {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private final Map<String, Object> properties = new LinkedHashMap<>();
    private final List<String> required = new ArrayList<>();

    private ToolSchema() {}

    public static ToolSchema object() {
        return new ToolSchema();
    }

    public ToolSchema string(String name, String description) {
        return property(name, Map.of("type", "string", "description", description));
    }

    public ToolSchema integer(String name, String description, int minimum, int maximum) {
        return property(name, Map.of("type", "integer", "description", description, "minimum", minimum, "maximum", maximum));
    }

    public ToolSchema enumeration(String name, String description, List<String> values) {
        return property(name, Map.of("type", "string", "description", description, "enum", values));
    }

    public ToolSchema enumArray(String name, String description, List<String> values) {
        return property(name, Map.of("type", "array", "description", description, "items", Map.of("type", "string", "enum", values)));
    }

    public ToolSchema stringArray(String name, String description) {
        return property(name, Map.of("type", "array", "description", description, "items", Map.of("type", "string")));
    }

    /** Liste von Objekten mit Zahlenfeldern. */
    public ToolSchema objectArray(String name, String description, Map<String, String> numberFields) {
        Map<String, Object> items = new LinkedHashMap<>();
        numberFields.forEach((field, text) -> items.put(field, Map.of("type", "number", "description", text)));
        return property(name, Map.of("type", "array", "description", description, "items", Map.of("type", "object", "properties", items)));
    }

    public ToolSchema required(String... names) {
        required.addAll(List.of(names));
        return this;
    }

    private ToolSchema property(String name, Map<String, Object> schema) {
        properties.put(name, schema);
        return this;
    }

    /** Eigenschaften für die Werkzeugbeschreibung im Textprotokoll. */
    public Map<String, Object> properties() {
        return properties;
    }

    public String toJson() {
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", "object");
        schema.put("properties", properties);
        if (!required.isEmpty()) {
            schema.put("required", required);
        }
        return JSON.writeValueAsString(schema);
    }
}
