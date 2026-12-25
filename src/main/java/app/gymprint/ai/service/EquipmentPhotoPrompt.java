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
 * der erlaubten Gerätetypen und nennt je erkennbarem Gerät im Bild (höchstens {@link #MAX_DEVICES}) eine kurze Lage im
 * Bild und höchstens {@link #MAX_CANDIDATES} Kandidaten mit Typ-ID, Sicherheit, optional Hersteller und Modell als Text
 * und sichtbaren Merkmalen. Gültig sind nur IDs aus der Liste: unbekannte und doppelte fallen weg, nichts wird geraten
 * (Muster wie {@code ProgramDesign}, docs/02 §3.7.12). Vor den Kandidaten beschreibt das Modell jedes Gerät in
 * {@code observation} (Arbeitsnotiz, verworfen, nie gespeichert oder protokolliert); bei erkennbarem Gerät nennt es
 * immer den nächstliegenden Typ, notfalls mit geringer Sicherheit. Für den KI-Chat erklärt es jedes Gerät in
 * {@code explanation} kurz in der Sprache der Person (was es ist, wie man es benutzt, welche Muskeln es trainiert).
 */
final class EquipmentPhotoPrompt {

    static final int MAX_DEVICES = 6;
    static final int MAX_CANDIDATES = 3;
    static final int MAX_FEATURES = 4;
    static final int MAX_FEATURE = 60;
    static final int MAX_NAME = 60;
    static final int MAX_POSITION = 40;
    static final int MAX_OBSERVATION = 400;
    static final int MAX_EXPLANATION = 500;

    /** Gerätetyp für die Liste im Prompt. */
    record Type(String id, String nameEn, List<String> synonyms) {}

    /** Gültiger Kandidat nach der Prüfung. */
    record Candidate(String deviceTypeId, double confidence, String manufacturer, String model, List<String> features) {}

    /**
     * Ein Gerät im Bild mit Lage und Erklärung (Texte in der Sprache der Person, dürfen fehlen) und seinen Kandidaten.
     */
    record Device(String position, String explanation, List<Candidate> candidates) {}

    private EquipmentPhotoPrompt() {}

    /**
     * Systemtext mit der Typliste (gleich für alle Personen, damit der Anbieter ihn zwischenspeichern kann). Synonyme
     * helfen bei Herstellerbezeichnungen.
     */
    static String system(List<Type> types) {
        StringBuilder text = new StringBuilder(
            """
            You identify gym equipment in a single photo for a training app.
            The photo may show one device or several. List every distinct piece of gym equipment that is clearly
            visible and recognisable, the most prominent first, at most 6. Skip devices that are mostly cut off or too
            far away to tell what they are, and loose accessories (mats, bottles, single plates). A rack of dumbbells or
            kettlebells counts as one device.

            For each device, in this order:
            1. "observation": one or two short sentences in English: how a person uses it (sitting, standing, lying),
               where the handles, pads, seat and backrest are, which movement the arms or levers allow, how the weight
               is loaded (weight stack, plates, none) and any brand or model text you can read on it. This is your
               working note; it is not shown to anyone.
            2. "position": where the device is in the photo, 1 to 4 words (e.g. "front", "back left"), in the language
               given by the user message.
            3. "explanation": two or three short sentences for a gym member, in the language given by the user
               message: what this device is, how it is used (starting position and movement) and which muscles it
               mainly trains. Plain text without markdown, no brand names unless readable on the device, nothing about
               people in the photo.
            4. "candidates": the device types from the list below that best match this device, best first, at most 3.

            Rules:
            - Use only ids from the list. Never invent ids.
            - Always give your best guess for each device you list: if no type fits exactly, give the closest types
              with a low confidence. Return an empty device list only if there is no gym equipment at all.
            - confidence between 0 and 1: how sure you are that this id is right for this device.
            - Combination machines (one device for two exercises, e.g. pec fly and rear delt with swivelling arms, leg
              extension and leg curl, chest press and shoulder press) have their own type; prefer it over the single
              types when the device can be set up for both movements, and give the single types as alternatives.
            - The same type may appear for two devices if the photo shows two such devices.
            - manufacturer and model: only if a brand or model name is readable on that device itself (logo on the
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

    /** Begleittext zum Bild; nur die Sprache der Texte, keine Angaben zu Person, Gym oder Ort. */
    static String user(String language) {
        return "Which device types are in this photo? Write position, explanation and features in " + ("en".equals(language) ? "English" : "German") + ".";
    }

    static String format() {
        return "Answer ONLY with JSON: {\"devices\": [{\"observation\": \"Seated machine, sled at 45°, plates on loading pins\", \"position\": \"vorne\", \"explanation\": \"Beinpresse im 45°-Winkel: Du sitzt mit dem Rücken am Polster und drückst den Schlitten mit den Füßen nach oben. Sie trainiert vor allem Oberschenkel und Gesäß.\", \"candidates\": [{\"deviceTypeId\": \"eq-leg-press-45\", \"confidence\": 0.8, \"manufacturer\": null, \"model\": null, \"features\": [\"45° sled\"]}]}]}";
    }

    /** JSON-Schema der Antwort; Typ-IDs als Aufzählung der erlaubten Liste. */
    static String schema(List<String> typeIds, JsonMapper json) {
        Map<String, Object> candidate = object(
            "deviceTypeId", Map.of("type", "string", "enum", typeIds),
            "confidence", Map.of("type", "number", "minimum", 0, "maximum", 1),
            "manufacturer", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "model", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "features", Map.of("type", "array", "maxItems", MAX_FEATURES, "items", Map.of("type", "string", "maxLength", MAX_FEATURE))
        );
        // Beobachtung zuerst: Das Modell beschreibt das Gerät, bevor es sich auf eine ID festlegt (ohne Denken der
        // einzige Platz zum Abwägen); gelesen wird sie nicht
        Map<String, Object> device = object(
            "observation", Map.of("type", "string", "maxLength", MAX_OBSERVATION),
            "position", Map.of("type", "string", "maxLength", MAX_POSITION),
            "explanation", Map.of("type", "string", "maxLength", MAX_EXPLANATION),
            "candidates", Map.of("type", "array", "maxItems", MAX_CANDIDATES, "items", candidate)
        );
        Map<String, Object> schema = object("devices", Map.of("type", "array", "maxItems", MAX_DEVICES, "items", device));
        return json.writeValueAsString(schema);
    }

    /** Objekt mit allen Eigenschaften als Pflicht, in der angegebenen Reihenfolge. */
    private static Map<String, Object> object(Object... pairs) {
        Map<String, Object> properties = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            properties.put((String) pairs[i], pairs[i + 1]);
        }
        Map<String, Object> object = new LinkedHashMap<>();
        object.put("type", "object");
        object.put("additionalProperties", false);
        object.put("required", List.copyOf(properties.keySet()));
        object.put("properties", properties);
        return object;
    }

    /**
     * Liest die Antwort tolerant: je Gerät fallen Kandidaten mit unbekannter oder doppelter ID weg, Sicherheit auf 0
     * bis 1 begrenzt, Texte gekürzt und ohne Steuerzeichen, nach Sicherheit sortiert; Geräte ohne gültigen Kandidaten
     * fallen weg, höchstens {@link #MAX_DEVICES} in der Reihenfolge der Antwort. Unlesbares ergibt eine leere Liste.
     */
    static List<Device> parse(String output, Set<String> allowed, JsonMapper json) {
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
        List<Device> devices = new ArrayList<>();
        for (JsonNode node : root.path("devices")) {
            List<Candidate> candidates = candidates(node.path("candidates"), allowed);
            if (!candidates.isEmpty() && devices.size() < MAX_DEVICES) {
                devices.add(new Device(clean(text(node, "position"), MAX_POSITION), clean(text(node, "explanation"), MAX_EXPLANATION), candidates));
            }
        }
        return List.copyOf(devices);
    }

    private static List<Candidate> candidates(JsonNode list, Set<String> allowed) {
        List<Candidate> candidates = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>();
        for (JsonNode node : list) {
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
