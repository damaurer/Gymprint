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
 *
 * <p>Je Gerät liest das Modell, soweit erkennbar, die Gewichte ab (kleinstes, größtes Gewicht und Abstufung, ADR 0124)
 * und zählt gleiche Geräte nebeneinander ({@code count}); Pfund rechnet {@link #parse} in kg um, Unplausibles fällt
 * weg. Beim Erfassen eines Studios ({@link Mode#SURVEY}) kommen alle Fotos in einem Aufruf: Jedes Gerät steht nur
 * einmal in der Antwort, auch wenn es auf mehreren Fotos zu sehen ist, mit den Nummern dieser Fotos
 * ({@code photos}); ohne Erklärung, damit die Antwort für viele Geräte kurz bleibt.
 */
final class EquipmentPhotoPrompt {

    /** Ein Foto ({@link #SINGLE}, auch im KI-Chat) oder alle Fotos eines Studios in einem Aufruf ({@link #SURVEY}). */
    enum Mode {
        SINGLE,
        SURVEY;

        int maxDevices() {
            return this == SURVEY ? MAX_SURVEY_DEVICES : MAX_DEVICES;
        }
    }

    static final int MAX_DEVICES = 6;
    /** Höchstens so viele Geräte beim Erfassen eines Studios (alle Fotos zusammen). */
    static final int MAX_SURVEY_DEVICES = 60;
    /** Höchstens so viele gleiche Geräte je Eintrag (wie die Anzahl am Gerät, {@code EQUIPMENT_LIMITS.quantity}). */
    static final int MAX_COUNT = 99;
    /** Größtes plausibles Gewicht in kg (Gewichte am Gerät haben 7 Stellen, 2 nach dem Komma). */
    static final double MAX_WEIGHT_KG = 1000;
    static final double KG_PER_LB = 0.45359237;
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
    record Device(String position, String explanation, List<Candidate> candidates, int count, List<Integer> photos, Weights weights) {
        Device(String position, String explanation, List<Candidate> candidates) {
            this(position, explanation, candidates, 1, List.of(1), null);
        }
    }

    /**
     * Abgelesene Gewichte in kg mit zwei Nachkommastellen (wie am Gerät); jede Angabe darf fehlen, ganz ohne Angabe gibt
     * es keine {@code Weights}.
     */
    record Weights(Double min, Double max, Double step) {}

    private EquipmentPhotoPrompt() {}

    /**
     * Systemtext mit der Typliste (gleich für alle Personen, damit der Anbieter ihn zwischenspeichern kann). Synonyme
     * helfen bei Herstellerbezeichnungen.
     */
    static String system(List<Type> types) {
        return system(types, Mode.SINGLE);
    }

    static String system(List<Type> types, Mode mode) {
        StringBuilder text = new StringBuilder(mode == Mode.SURVEY ? SURVEY_INTRO : SINGLE_INTRO).append(RULES);
        for (Type type : types) {
            text.append(type.id()).append(": ").append(type.nameEn());
            if (!type.synonyms().isEmpty()) {
                text.append(" | ").append(String.join(", ", type.synonyms()));
            }
            text.append('\n');
        }
        return text.toString();
    }

    private static final String SINGLE_INTRO =
        """
        You identify gym equipment in a single photo for a training app.
        The photo may show one device or several. List every distinct piece of gym equipment that is clearly
        visible and recognisable, the most prominent first, at most 6. Skip devices that are mostly cut off or too
        far away to tell what they are, and loose accessories (mats, bottles, single plates). A rack of dumbbells or
        kettlebells counts as one device.

        For each device, in this order:
        1. "observation": one or two short sentences in English: how a person uses it (sitting, standing, lying),
           where the handles, pads, seat and backrest are, which movement the arms or levers allow, how the weight
           is loaded (weight stack, plates, none), the numbers you can read on the weight stack, plates or dumbbells
           and any brand or model text you can read on it. This is your working note; it is not shown to anyone.
        2. "position": where the device is in the photo, 1 to 4 words (e.g. "front", "back left"), in the language
           given by the user message.
        3. "explanation": two or three short sentences for a gym member, in the language given by the user
           message: what this device is, how it is used (starting position and movement) and which muscles it
           mainly trains. Plain text without markdown, no brand names unless readable on the device, nothing about
           people in the photo.
        4. "count": how many identical devices of this kind stand side by side in the photo (usually 1).
        5. "weightUnit", "weightMin", "weightMax", "weightStep": see the weight rules below.
        6. "candidates": the device types from the list below that best match this device, best first, at most 3.
        """;

    private static final String SURVEY_INTRO =
        """
        You take stock of all gym equipment of one gym for a training app. You get several photos of the same gym,
        numbered in the order they are sent (photo 1 is the first image). Together they should cover the whole gym.
        List every distinct piece of gym equipment that is clearly visible and recognisable in any of the photos,
        at most 60, in the order of the photos. Skip devices that are mostly cut off or too far away to tell what
        they are, and loose accessories (mats, bottles, single plates). A rack of dumbbells or kettlebells counts as
        one device.

        The photos overlap: the same physical device may appear in several photos, from another angle or in the
        background. List each physical device only once and give all photos it appears in. Two devices of the same
        type that stand in different places are two devices; identical devices side by side (a row of treadmills)
        are one entry with their count.

        For each device, in this order:
        1. "observation": one short sentence in English: how a person uses it, how the weight is loaded, the
           numbers you can read on the weight stack, plates or dumbbells and any readable brand or model text. This
           is your working note; it is not shown to anyone.
        2. "photos": the numbers of all photos that show this device, the clearest first.
        3. "position": where the device is in its clearest photo, 1 to 4 words (e.g. "front", "back left"), in the
           language given by the user message.
        4. "count": how many identical devices of this kind stand side by side (usually 1).
        5. "weightUnit", "weightMin", "weightMax", "weightStep": see the weight rules below.
        6. "candidates": the device types from the list below that best match this device, best first, at most 3.
        """;

    private static final String RULES =
        """

        Weight rules (only what you can read, never typical values from memory):
        - Weight stack: weightMin = number on the top plate, weightMax = number on the lowest plate, weightStep =
          difference between two neighbouring plates.
        - Dumbbell or kettlebell rack: weightMin = lightest, weightMax = heaviest, weightStep = usual difference
          between neighbouring pairs.
        - Plate-loaded machines, benches, racks, cardio machines or unreadable numbers: null.
        - weightUnit: "kg" or "lb" as printed on the device (no unit printed: "kg"); null if all three weights are
          null. Give the numbers exactly as printed, do not convert.

        Rules:
        - Use only ids from the list. Never invent ids.
        - Always give your best guess for each device you list: if no type fits exactly, give the closest types
          with a low confidence. Return an empty device list only if there is no gym equipment at all.
        - confidence between 0 and 1: how sure you are that this id is right for this device.
        - Combination machines (one device for two exercises, e.g. pec fly and rear delt with swivelling arms, leg
          extension and leg curl, chest press and shoulder press) have their own type; prefer it over the single
          types when the device can be set up for both movements, and give the single types as alternatives.
        - The same type may appear for two devices if the photos show two such devices.
        - manufacturer and model: only if a brand or model name is readable on that device itself (logo on the
          frame, shroud, seat or a placard), else null. A brand that is only visible on other devices is not
          enough.
        - features: up to 4 short visible features that support the choice (e.g. "weight stack", "45° sled"),
          in the language given by the user message.
        - Ignore people, faces, name tags, screens and anything that is not equipment; never describe people.

        Device types (id: name | synonyms):
        """;

    /** Begleittext zum Bild; nur die Sprache der Texte, keine Angaben zu Person, Gym oder Ort. */
    static String user(String language) {
        return "Which device types are in this photo? Write position, explanation and features in " + languageName(language) + ".";
    }

    /** Begleittext zu allen Fotos eines Studios; nur Zahl der Fotos und Sprache. */
    static String surveyUser(String language, int photos) {
        return "Here are " + photos + " photos of one gym. Which devices does the gym have? Write position and features in " + languageName(language) + ".";
    }

    private static String languageName(String language) {
        return "en".equals(language) ? "English" : "German";
    }

    static String format() {
        return format(Mode.SINGLE);
    }

    static String format(Mode mode) {
        if (mode == Mode.SURVEY) {
            return "Answer ONLY with JSON: {\"devices\": [{\"observation\": \"Seated machine, weight stack 5 to 100 kg in 5 kg plates\", \"photos\": [2, 5], \"position\": \"hinten links\", \"count\": 1, \"weightUnit\": \"kg\", \"weightMin\": 5, \"weightMax\": 100, \"weightStep\": 5, \"candidates\": [{\"deviceTypeId\": \"eq-lat-pulldown\", \"confidence\": 0.8, \"manufacturer\": null, \"model\": null, \"features\": [\"Steckgewicht\"]}]}]}";
        }
        return "Answer ONLY with JSON: {\"devices\": [{\"observation\": \"Seated machine, sled at 45°, plates on loading pins\", \"position\": \"vorne\", \"explanation\": \"Beinpresse im 45°-Winkel: Du sitzt mit dem Rücken am Polster und drückst den Schlitten mit den Füßen nach oben. Sie trainiert vor allem Oberschenkel und Gesäß.\", \"count\": 1, \"weightUnit\": null, \"weightMin\": null, \"weightMax\": null, \"weightStep\": null, \"candidates\": [{\"deviceTypeId\": \"eq-leg-press-45\", \"confidence\": 0.8, \"manufacturer\": null, \"model\": null, \"features\": [\"45° sled\"]}]}]}";
    }

    /** JSON-Schema der Antwort; Typ-IDs als Aufzählung der erlaubten Liste. */
    static String schema(List<String> typeIds, JsonMapper json) {
        return schema(typeIds, json, Mode.SINGLE, 1);
    }

    /** JSON-Schema der Antwort; beim Erfassen eines Studios mit {@code photos} (Nummern 1 bis {@code photos}). */
    static String schema(List<String> typeIds, JsonMapper json, Mode mode, int photos) {
        Map<String, Object> candidate = object(
            "deviceTypeId", Map.of("type", "string", "enum", typeIds),
            "confidence", Map.of("type", "number", "minimum", 0, "maximum", 1),
            "manufacturer", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "model", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "features", Map.of("type", "array", "maxItems", MAX_FEATURES, "items", Map.of("type", "string", "maxLength", MAX_FEATURE))
        );
        // Beobachtung zuerst: Das Modell beschreibt das Gerät, bevor es sich auf eine ID festlegt (ohne Denken der
        // einzige Platz zum Abwägen); gelesen wird sie nicht
        Map<String, Object> weight = Map.of("type", List.of("number", "null"), "minimum", 0);
        List<Object> pairs = new ArrayList<>(List.of("observation", Map.of("type", "string", "maxLength", MAX_OBSERVATION)));
        if (mode == Mode.SURVEY) {
            pairs.addAll(List.of("photos", Map.of("type", "array", "minItems", 1, "maxItems", photos, "items", Map.of("type", "integer", "minimum", 1, "maximum", photos))));
        }
        pairs.addAll(List.of("position", Map.of("type", "string", "maxLength", MAX_POSITION)));
        if (mode == Mode.SINGLE) {
            pairs.addAll(List.of("explanation", Map.of("type", "string", "maxLength", MAX_EXPLANATION)));
        }
        pairs.addAll(
            List.of(
                "count", Map.of("type", "integer", "minimum", 1, "maximum", MAX_COUNT),
                "weightUnit", Map.of("type", List.of("string", "null"), "enum", java.util.Arrays.asList("kg", "lb", null)),
                "weightMin", weight,
                "weightMax", weight,
                "weightStep", weight,
                "candidates", Map.of("type", "array", "maxItems", MAX_CANDIDATES, "items", candidate)
            )
        );
        Map<String, Object> device = object(pairs.toArray());
        Map<String, Object> schema = object("devices", Map.of("type", "array", "maxItems", mode.maxDevices(), "items", device));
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
        return parse(output, allowed, json, Mode.SINGLE, 1);
    }

    /**
     * Wie {@link #parse(String, Set, JsonMapper)}; beim Erfassen eines Studios gelten nur Fotonummern von 1 bis
     * {@code photos} (doppelte und fremde fallen weg, ohne gültige Nummer das erste Foto), höchstens
     * {@link #MAX_SURVEY_DEVICES} Geräte, ohne Erklärung.
     */
    static List<Device> parse(String output, Set<String> allowed, JsonMapper json, Mode mode, int photos) {
        JsonNode root = read(output, json);
        if (root == null && mode == Mode.SURVEY) {
            root = read(completeDevices(output), json);
        }
        if (root == null) {
            return List.of();
        }
        List<Device> devices = new ArrayList<>();
        for (JsonNode node : root.path("devices")) {
            List<Candidate> candidates = candidates(node.path("candidates"), allowed);
            if (!candidates.isEmpty() && devices.size() < mode.maxDevices()) {
                devices.add(
                    new Device(
                        clean(text(node, "position"), MAX_POSITION),
                        mode == Mode.SINGLE ? clean(text(node, "explanation"), MAX_EXPLANATION) : null,
                        candidates,
                        count(node.path("count")),
                        mode == Mode.SURVEY ? photos(node.path("photos"), photos) : List.of(1),
                        weights(node)
                    )
                );
            }
        }
        return List.copyOf(devices);
    }

    /**
     * Ist die Antwort eines Studios mitten in der Liste abgebrochen (Ausgabegrenze) oder am Höchstwert der Geräte
     * angekommen? Dann fehlen womöglich Geräte, und die Person soll es erfahren.
     */
    static boolean incomplete(String output, JsonMapper json) {
        JsonNode root = read(output, json);
        return root == null ? completeDevices(output) != null : root.path("devices").size() >= MAX_SURVEY_DEVICES;
    }

    private static JsonNode read(String output, JsonMapper json) {
        if (output == null) {
            return null;
        }
        int start = output.indexOf('{');
        int end = output.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return null;
        }
        try {
            return json.readTree(output.substring(start, end + 1));
        } catch (RuntimeException e) {
            return null;
        }
    }

    /** Abgebrochene Antwort bis zum letzten vollständigen Gerät, wieder geschlossen; ohne eines {@code null}. */
    private static String completeDevices(String output) {
        int start = output == null ? -1 : output.indexOf('{');
        if (start < 0) {
            return null;
        }
        int depth = 0;
        int last = -1;
        boolean quoted = false;
        for (int i = start; i < output.length(); i++) {
            char c = output.charAt(i);
            if (quoted) {
                if (c == '\\') {
                    i++;
                } else if (c == '"') {
                    quoted = false;
                }
            } else if (c == '"') {
                quoted = true;
            } else if (c == '{' || c == '[') {
                depth++;
            } else if (c == '}' || c == ']') {
                depth--;
                // Tiefe 2: in der Liste „devices“ des äußeren Objekts
                if (c == '}' && depth == 2) {
                    last = i;
                }
            }
        }
        return last < 0 ? null : output.substring(start, last + 1) + "]}";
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

    private static int count(JsonNode node) {
        if (!node.isNumber()) {
            return 1;
        }
        double value = node.asDouble();
        return Double.isFinite(value) ? (int) Math.max(1, Math.min(MAX_COUNT, Math.round(value))) : 1;
    }

    private static List<Integer> photos(JsonNode list, int photos) {
        Set<Integer> numbers = new LinkedHashSet<>();
        for (JsonNode node : list) {
            if (node.isIntegralNumber() && node.asInt() >= 1 && node.asInt() <= photos) {
                numbers.add(node.asInt());
            }
        }
        return numbers.isEmpty() ? List.of(1) : List.copyOf(numbers);
    }

    /**
     * Gewichte in kg (Pfund umgerechnet), auf zwei Nachkommastellen; nur positive Werte bis {@link #MAX_WEIGHT_KG}.
     * Kleinstes über größtem verwirft alle Angaben, eine Abstufung über der Spanne (bzw. über dem größten Gewicht)
     * fällt weg.
     */
    static Weights weights(JsonNode node) {
        String unit = node.path("weightUnit").asString("kg").strip();
        double factor = "lb".equalsIgnoreCase(unit) || "lbs".equalsIgnoreCase(unit) ? KG_PER_LB : 1;
        Double min = kg(node.path("weightMin"), factor);
        Double max = kg(node.path("weightMax"), factor);
        Double step = kg(node.path("weightStep"), factor);
        if (min != null && max != null && min > max) {
            // Verwechselt oder falsch gelesen: dann keiner Angabe trauen
            return null;
        }
        Double span = max;
        if (min != null && max != null && max > min) {
            span = max - min;
        }
        if (step != null && span != null && step > span + 0.005) {
            step = null;
        }
        return min == null && max == null && step == null ? null : new Weights(min, max, step);
    }

    private static Double kg(JsonNode node, double factor) {
        if (!node.isNumber()) {
            return null;
        }
        double value = node.asDouble() * factor;
        if (!Double.isFinite(value) || value <= 0 || value > MAX_WEIGHT_KG) {
            return null;
        }
        double rounded = Math.round(value * 100) / 100.0;
        return rounded > 0 ? rounded : null;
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
