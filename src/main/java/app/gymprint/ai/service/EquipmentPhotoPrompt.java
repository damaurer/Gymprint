package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Prompt, Schema und Prüfung der Geräteerkennung per Foto (#253, ADR 0109): das Modell bekommt das Bild und die Liste
 * der erlaubten Gerätetypen und nennt höchstens {@link #MAX_CANDIDATES} Kandidaten mit Typ-ID, Sicherheit, optional
 * Hersteller und Modell als Text und sichtbaren Merkmalen. Gültig sind nur IDs aus der Liste: unbekannte und doppelte
 * fallen weg, nichts wird geraten (Muster wie {@code ProgramDesign}, docs/02 §3.7.12). Vor den Kandidaten beschreibt
 * das Modell das Gerät in {@code observation} (Arbeitsnotiz, verworfen, nie gespeichert oder protokolliert); bei
 * erkennbarem Gerät nennt es immer den nächstliegenden Typ, notfalls mit geringer Sicherheit.
 */
final class EquipmentPhotoPrompt {

    static final int MAX_CANDIDATES = 3;
    static final int MAX_FEATURES = 4;
    static final int MAX_FEATURE = 60;
    static final int MAX_NAME = 60;
    static final int MAX_OBSERVATION = 400;

    /** Gerätetyp für die Liste im Prompt. */
    record Type(String id, String nameEn, List<String> synonyms) {}

    /** Gültiger Kandidat nach der Prüfung. */
    record Candidate(String deviceTypeId, double confidence, String manufacturer, String model, List<String> features) {}

    private EquipmentPhotoPrompt() {}

    /**
     * Systemtext mit der Typliste (gleich für alle Personen, damit der Anbieter ihn zwischenspeichern kann). Synonyme
     * helfen bei Herstellerbezeichnungen.
     */
    static String system(List<Type> types) {
        StringBuilder text = new StringBuilder(
            """
            You identify gym equipment in a single photo for a training app.
            Pick the device types from the list below that best match the main piece of equipment in the photo
            (the device in the foreground or in the centre; other devices in the background do not count).

            How to answer:
            1. First fill "observation": one or two short sentences in English about the main device: how a person
               uses it (sitting, standing, lying), where the handles, pads, seat and backrest are, which movement the
               arms or levers allow, how the weight is loaded (weight stack, plates, none) and any brand or model text
               you can read. This is your working note; it is not shown to anyone.
            2. Then list the candidates, best first, at most 3.

            Rules:
            - Use only ids from the list. Never invent ids.
            - Always give your best guess when the photo shows gym equipment: if no type fits exactly, return the
              closest types with a low confidence. Return an empty list only if there is no gym equipment at all.
            - confidence between 0 and 1: how sure you are that this id is right.
            - Combination machines (one device for two exercises, e.g. pec fly and rear delt with swivelling arms, leg
              extension and leg curl, chest press and shoulder press) have their own type; prefer it over the single
              types when the device can be set up for both movements, and give the single types as alternatives.
            - manufacturer and model: only if a brand or model name is readable on the main device itself (logo on the
              frame, shroud, seat or a placard), else null. A brand that is only visible on other devices is not
              enough.
            - features: up to 4 short visible features that support the choice (e.g. "weight stack", "45° sled"),
              in the language given by the user message.
            - Ignore people, faces, name tags, screens and anything that is not equipment; never describe people.

            Device types (id: name | synonyms):
            """
        );
        for (Type type : types) {
            text.append(type.id()).append(": ").append(type.nameEn());
            if (!type.synonyms().isEmpty()) {
                text.append(" | ").append(String.join(", ", type.synonyms()));
            }
            text.append('\n');
        }
        return text.toString();
    }

    /** Begleittext zum Bild; nur die Sprache der Merkmale, keine Angaben zu Person, Gym oder Ort. */
    static String user(String language) {
        return "Which device types are in this photo? Write the features in " + ("en".equals(language) ? "English" : "German") + ".";
    }

    static String format() {
        return "Answer ONLY with JSON: {\"observation\": \"Seated machine, sled at 45°, plates on loading pins\", \"candidates\": [{\"deviceTypeId\": \"eq-leg-press-45\", \"confidence\": 0.8, \"manufacturer\": null, \"model\": null, \"features\": [\"45° sled\"]}]}";
    }

    /** JSON-Schema der Antwort; Typ-IDs als Aufzählung der erlaubten Liste. */
    static String schema(List<String> typeIds, JsonMapper json) {
        Map<String, Object> candidate = new LinkedHashMap<>();
        Map<String, Object> properties = new LinkedHashMap<>();
        properties.put("deviceTypeId", Map.of("type", "string", "enum", typeIds));
        properties.put("confidence", Map.of("type", "number", "minimum", 0, "maximum", 1));
        properties.put("manufacturer", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME));
        properties.put("model", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME));
        properties.put("features", Map.of("type", "array", "maxItems", MAX_FEATURES, "items", Map.of("type", "string", "maxLength", MAX_FEATURE)));
        candidate.put("type", "object");
        candidate.put("additionalProperties", false);
        candidate.put("required", List.copyOf(properties.keySet()));
        candidate.put("properties", properties);
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", "object");
        schema.put("additionalProperties", false);
        // Beobachtung zuerst: Das Modell beschreibt das Gerät, bevor es sich auf eine ID festlegt (ohne Denken der
        // einzige Platz zum Abwägen); gelesen wird sie nicht
        Map<String, Object> top = new LinkedHashMap<>();
        top.put("observation", Map.of("type", "string", "maxLength", MAX_OBSERVATION));
        top.put("candidates", Map.of("type", "array", "maxItems", MAX_CANDIDATES, "items", candidate));
        schema.put("required", List.copyOf(top.keySet()));
        schema.put("properties", top);
        return json.writeValueAsString(schema);
    }

    /**
     * Liest die Antwort tolerant: Kandidaten mit unbekannter oder doppelter ID fallen weg, Sicherheit auf 0 bis 1
     * begrenzt, Texte gekürzt und ohne Steuerzeichen; sortiert nach Sicherheit. Unlesbares ergibt eine leere Liste.
     */
    static List<Candidate> parse(String output, Set<String> allowed, JsonMapper json) {
        if (output == null || output.isBlank()) {
            return List.of();
        }
        String text = output.strip();
        int start = text.indexOf('{');
        int end = text.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return List.of();
        }
        JsonNode root;
        try {
            root = json.readTree(text.substring(start, end + 1));
        } catch (RuntimeException e) {
            return List.of();
        }
        List<Candidate> candidates = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>();
        for (JsonNode node : root.path("candidates")) {
            String id = node.path("deviceTypeId").asString("").strip();
            if (!allowed.contains(id) || !seen.add(id)) {
                continue;
            }
            double confidence = node.path("confidence").isNumber() ? node.path("confidence").asDouble() : 0;
            confidence = Double.isFinite(confidence) ? Math.max(0, Math.min(1, confidence)) : 0;
            List<String> features = new ArrayList<>();
            for (JsonNode feature : node.path("features")) {
                String clean = clean(feature.isString() ? feature.asString() : null, MAX_FEATURE);
                if (clean != null && features.size() < MAX_FEATURES && !features.contains(clean)) {
                    features.add(clean);
                }
            }
            candidates.add(new Candidate(id, Math.round(confidence * 100) / 100.0, clean(text(node, "manufacturer"), MAX_NAME), clean(text(node, "model"), MAX_NAME), List.copyOf(features)));
        }
        candidates.sort((a, b) -> Double.compare(b.confidence(), a.confidence()));
        return List.copyOf(candidates.subList(0, Math.min(MAX_CANDIDATES, candidates.size())));
    }

    private static String text(JsonNode node, String field) {
        JsonNode value = node.path(field);
        return value.isString() ? value.asString() : null;
    }

    /** Ohne Steuerzeichen, Leerraum zusammengefasst, höchstens {@code max} Zeichen; leer = {@code null}. */
    static String clean(String text, int max) {
        if (text == null) {
            return null;
        }
        String clean = text.replaceAll("[\\p{Cc}\\p{Cf}]", " ").replaceAll("\\s+", " ").strip();
        if (clean.isEmpty() || "null".equalsIgnoreCase(clean)) {
            return null;
        }
        return clean.length() > max ? clean.substring(0, max).strip() : clean;
    }
}
