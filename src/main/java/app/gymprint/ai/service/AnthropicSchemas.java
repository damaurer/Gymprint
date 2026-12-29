package app.gymprint.ai.service;

import java.util.List;
import java.util.Set;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Bringt JSON-Schemas der strukturierten Ausgabe in die Form, die Claude annimmt (#252, ADR 0108): jedes Objekt mit
 * {@code additionalProperties: false}, ohne Zahlen-, Text- und Längengrenzen (die Anthropic nicht unterstützt). Die
 * Grenzen prüft Gymprint nach der Antwort ohnehin selbst ({@code ProgramDesign}, {@code PlanGenerator},
 * {@code VoiceCommandPrompt}); der Anbieter bekommt nur die Form.
 *
 * <p>Eine Auswahl, die auch {@code null} erlaubt ({@code "type": ["string", "null"]} neben {@code enum}), lehnt Claude
 * mit 400 ab; sie wird zu {@code anyOf} aus der Auswahl ohne {@code null} und {@code {"type": "null"}}.
 */
final class AnthropicSchemas {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final Set<String> UNSUPPORTED = Set.of(
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "minLength",
        "maxLength",
        "maxItems",
        "uniqueItems",
        "minProperties",
        "maxProperties"
    );
    private static final List<String> NESTED_OBJECTS = List.of("properties", "$defs", "definitions");
    private static final List<String> NESTED_SCHEMAS = List.of("items", "additionalItems", "not");
    private static final List<String> NESTED_LISTS = List.of("anyOf", "allOf", "oneOf", "prefixItems");

    private AnthropicSchemas() {}

    static String normalize(String schema) {
        JsonNode root = JSON.readTree(schema);
        if (!(root instanceof ObjectNode object)) {
            return schema;
        }
        normalize(object);
        return JSON.writeValueAsString(object);
    }

    private static void normalize(ObjectNode node) {
        UNSUPPORTED.forEach(node::remove);
        splitNullableEnum(node);
        JsonNode minItems = node.get("minItems");
        if (minItems != null && (!minItems.isIntegralNumber() || minItems.asInt() > 1)) {
            node.remove("minItems");
        }
        if (isObject(node)) {
            node.put("additionalProperties", false);
        }
        for (String key : NESTED_OBJECTS) {
            if (node.get(key) instanceof ObjectNode children) {
                for (JsonNode child : children.values()) {
                    if (child instanceof ObjectNode schema) {
                        normalize(schema);
                    }
                }
            }
        }
        for (String key : NESTED_SCHEMAS) {
            if (node.get(key) instanceof ObjectNode schema) {
                normalize(schema);
            }
        }
        for (String key : NESTED_LISTS) {
            if (node.get(key) instanceof ArrayNode list) {
                for (JsonNode child : list) {
                    if (child instanceof ObjectNode schema) {
                        normalize(schema);
                    }
                }
            }
        }
    }

    /** {@code enum} neben einer Typliste mit {@code null} als {@code anyOf}; Beschreibungen bleiben am Feld. */
    private static void splitNullableEnum(ObjectNode node) {
        if (!(node.get("type") instanceof ArrayNode types) || !(node.get("enum") instanceof ArrayNode values)) {
            return;
        }
        ArrayNode otherTypes = JSON.createArrayNode();
        types.forEach(type -> {
            if (!"null".equals(type.asString())) {
                otherTypes.add(type);
            }
        });
        if (otherTypes.isEmpty() || otherTypes.size() == types.size()) {
            return;
        }
        ArrayNode otherValues = JSON.createArrayNode();
        values.forEach(value -> {
            if (!value.isNull()) {
                otherValues.add(value);
            }
        });
        node.remove(List.of("type", "enum"));
        ArrayNode choices = node.putArray("anyOf");
        ObjectNode choice = choices.addObject();
        choice.set("type", otherTypes.size() == 1 ? otherTypes.get(0) : otherTypes);
        choice.set("enum", otherValues);
        choices.addObject().put("type", "null");
    }

    private static boolean isObject(ObjectNode node) {
        JsonNode type = node.get("type");
        if (type == null) {
            return node.has("properties");
        }
        if (type.isString()) {
            return "object".equals(type.asString());
        }
        if (type instanceof ArrayNode types) {
            for (JsonNode t : types) {
                if ("object".equals(t.asString())) {
                    return true;
                }
            }
        }
        return false;
    }
}
