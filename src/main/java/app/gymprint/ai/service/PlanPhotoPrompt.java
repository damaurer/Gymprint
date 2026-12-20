package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Prompt, Schema und Prüfung für „Trainingsplan vom Foto“ (ADR 0122): Das Modell liest einen fotografierten Plan
 * (Ausdruck, Handschrift, Bildschirmfoto einer anderen App) und gibt je Trainingstag einen Plan mit den Übungen in der
 * Reihenfolge des Fotos zurück: Text wie auf dem Foto, ein üblicher Name auf Deutsch und Englisch für den Abgleich mit
 * der Bibliothek und die Sätze einzeln („3 × 10“ wird zu drei Sätzen). Die Bibliothek sieht das Modell nicht; die
 * Zuordnung macht der Server über die Namen ({@code ExerciseService.existing}). Was nicht lesbar ist, bleibt leer statt
 * geraten. Vor den Plänen beschreibt das Modell in {@code observation}, was es sieht (Arbeitsnotiz, verworfen).
 */
final class PlanPhotoPrompt {

    static final int MAX_PLANS = 7;
    /** Wie {@code PLAN_LIMITS.exercises} im Client. */
    static final int MAX_EXERCISES = 50;
    /** Wie {@code PLAN_LIMITS.sets} im Client. */
    static final int MAX_SETS = 30;
    static final int MAX_NAME = 100;
    static final int MAX_TEXT = 120;
    static final int MAX_OBSERVATION = 600;

    static final int MAX_REPS = 999;
    static final double MAX_WEIGHT_KG = 1000;
    static final int MAX_DURATION_SECONDS = 24 * 3600;
    static final double MAX_DISTANCE_METERS = 1_000_000;
    static final int MAX_REST_SECONDS = 3600;
    private static final double KG_PER_LB = 0.45359237;

    /** Ein Satz; alle Werte dürfen fehlen. Gewicht schon in kg mit einer Nachkommastelle. */
    record PlanSet(Integer reps, Double weightKg, Integer durationSeconds, Double distanceMeters) {}

    /** Eine Übung, wie sie auf dem Foto steht, mit Namen für den Abgleich. */
    record Exercise(String text, String nameDe, String nameEn, List<PlanSet> sets, Integer restSeconds) {}

    /** Ein Trainingstag bzw. Plan; der Name darf fehlen. */
    record Plan(String name, List<Exercise> exercises) {}

    private PlanPhotoPrompt() {}

    /** Systemtext, gleich für alle Personen (der Anbieter kann ihn zwischenspeichern). */
    static String system() {
        return """
        You read a photographed workout plan for a training app: a printout, a handwritten sheet, a whiteboard or a
        screenshot of another app. Transcribe it into structured data. Do not invent anything.

        - "observation": one to three short sentences in English about what you see (layout, how many training days,
          how sets and reps are written). This is your working note; it is not shown to anyone.
        - "weightUnit": "kg" or "lb", as the plan uses it; "kg" if the plan gives no unit.
        - "plans": one entry per training day or plan on the photo (e.g. "Day A", "Push", "Monday"), in the order of
          the photo, at most 7. A photo with a single list of exercises is one plan.
          - "name": the heading of the day or plan as written, else null.
          - "exercises": in the order of the photo.
            - "text": the exercise as written on the photo, without sets and reps (fix only obvious spelling).
            - "nameDe" and "nameEn": the common German and English name of this exercise as a gym would call it,
              including the equipment if it is clear (e.g. "Bankdrücken mit der Langhantel" / "Barbell Bench Press").
              Expand abbreviations (e.g. "LH" = Langhantel, "KH" = Kurzhantel, "BB" = barbell, "DB" = dumbbell).
            - "sets": one entry per working set. "3x10" means three sets of 10 reps; "12/10/8" means three sets
              with 12, 10 and 8 reps; a rep range "8-12" counts as its lower number. Weight per set in weightUnit if
              given. Holds and cardio: durationSeconds and distanceMeters instead of reps. Leave values null that the
              plan does not give. If only the exercise is listed, give an empty list.
            - "restSeconds": rest between sets if the plan gives it, else null.
        - Skip warm-up notes, dates, signatures, logos and anything that is not an exercise.
        - Ignore names of people, gyms, trainers, phone numbers and addresses; never copy them into any field.
        """;
    }

    /** Begleittext zum Bild; nur die Sprache der Person für Namen ohne Übersetzung, keine Angaben zu Person oder Ort. */
    static String user(String language) {
        return "Read the workout plan on this photo. The person reads " + ("en".equals(language) ? "English" : "German") + ".";
    }

    static String format() {
        return "Answer ONLY with JSON: {\"observation\": \"One printed table, one day\", \"weightUnit\": \"kg\", \"plans\": [{\"name\": \"Tag A\", \"exercises\": [{\"text\": \"Bankdrücken LH\", \"nameDe\": \"Bankdrücken mit der Langhantel\", \"nameEn\": \"Barbell Bench Press\", \"sets\": [{\"reps\": 10, \"weight\": 60, \"durationSeconds\": null, \"distanceMeters\": null}], \"restSeconds\": 90}]}]}";
    }

    /** JSON-Schema der Antwort. */
    static String schema(JsonMapper json) {
        Map<String, Object> set = object(
            "reps", Map.of("type", List.of("integer", "null")),
            "weight", Map.of("type", List.of("number", "null")),
            "durationSeconds", Map.of("type", List.of("integer", "null")),
            "distanceMeters", Map.of("type", List.of("number", "null"))
        );
        Map<String, Object> exercise = object(
            "text", Map.of("type", "string", "maxLength", MAX_TEXT),
            "nameDe", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "nameEn", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "sets", Map.of("type", "array", "maxItems", MAX_SETS, "items", set),
            "restSeconds", Map.of("type", List.of("integer", "null"))
        );
        Map<String, Object> plan = object(
            "name", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME),
            "exercises", Map.of("type", "array", "maxItems", MAX_EXERCISES, "items", exercise)
        );
        Map<String, Object> schema = object(
            "observation", Map.of("type", "string", "maxLength", MAX_OBSERVATION),
            "weightUnit", Map.of("type", "string", "enum", List.of("kg", "lb")),
            "plans", Map.of("type", "array", "maxItems", MAX_PLANS, "items", plan)
        );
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
     * Liest die Antwort tolerant: Texte gekürzt und ohne Steuerzeichen, Werte außerhalb sinnvoller Grenzen fallen weg,
     * Pfund werden zu kg mit einer Nachkommastelle, Übungen ohne jeden Namen und Pläne ohne Übung fallen weg; höchstens
     * {@link #MAX_PLANS} Pläne, {@link #MAX_EXERCISES} Übungen und {@link #MAX_SETS} Sätze. Unlesbares ergibt eine leere
     * Liste.
     */
    static List<Plan> parse(String output, JsonMapper json) {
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
        boolean pounds = "lb".equalsIgnoreCase(root.path("weightUnit").asString("kg").strip());
        List<Plan> plans = new ArrayList<>();
        for (JsonNode node : root.path("plans")) {
            if (plans.size() >= MAX_PLANS) {
                break;
            }
            List<Exercise> exercises = new ArrayList<>();
            for (JsonNode item : node.path("exercises")) {
                if (exercises.size() >= MAX_EXERCISES) {
                    break;
                }
                Exercise exercise = exercise(item, pounds);
                if (exercise != null) {
                    exercises.add(exercise);
                }
            }
            if (!exercises.isEmpty()) {
                plans.add(new Plan(clean(text(node, "name"), MAX_NAME), List.copyOf(exercises)));
            }
        }
        return List.copyOf(plans);
    }

    private static Exercise exercise(JsonNode node, boolean pounds) {
        String nameDe = clean(text(node, "nameDe"), MAX_NAME);
        String nameEn = clean(text(node, "nameEn"), MAX_NAME);
        String written = clean(text(node, "text"), MAX_TEXT);
        if (written == null) {
            written = nameDe != null ? nameDe : nameEn;
        }
        if (written == null) {
            return null;
        }
        List<PlanSet> sets = new ArrayList<>();
        for (JsonNode set : node.path("sets")) {
            if (sets.size() >= MAX_SETS) {
                break;
            }
            Double weight = number(set.path("weight"), 0, pounds ? MAX_WEIGHT_KG / KG_PER_LB : MAX_WEIGHT_KG);
            if (weight != null) {
                weight = Math.round((pounds ? weight * KG_PER_LB : weight) * 10) / 10.0;
            }
            Double reps = number(set.path("reps"), 1, MAX_REPS);
            Double duration = number(set.path("durationSeconds"), 1, MAX_DURATION_SECONDS);
            Double distance = number(set.path("distanceMeters"), 0.1, MAX_DISTANCE_METERS);
            sets.add(new PlanSet(whole(reps), weight, whole(duration), distance == null ? null : Math.round(distance * 10) / 10.0));
        }
        Double rest = number(node.path("restSeconds"), 0, MAX_REST_SECONDS);
        return new Exercise(written, nameDe, nameEn, List.copyOf(sets), whole(rest));
    }

    /** Zahl innerhalb der Grenzen, sonst {@code null}. */
    private static Double number(JsonNode node, double min, double max) {
        if (!node.isNumber()) {
            return null;
        }
        double value = node.asDouble();
        return Double.isFinite(value) && value >= min && value <= max ? value : null;
    }

    private static Integer whole(Double value) {
        return value == null ? null : (int) Math.round(value);
    }

    private static String text(JsonNode node, String field) {
        JsonNode value = node.path(field);
        return value.isString() ? value.asString() : null;
    }

    private static String clean(String text, int max) {
        return EquipmentPhotoPrompt.clean(text, max);
    }
}
