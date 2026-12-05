package app.gymprint.ai.tool;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Rückfrage zu einem Vorschlag als Bedingungen (#108, FA-PROG-13, docs/02 §3.7.9): ein kleiner Schema-Aufruf macht aus
 * dem Wunsch („Bitte keine Beinpresse“) Namensteile auszuschließender Übungen und gemiedene oder bevorzugte Geräte.
 * Zusätzlich und ohne Modell erkennt {@link #fallback} Verneinungen wie „keine …“, „ohne …“. Abgeglichen wird
 * deterministisch gegen die Namen der Übungen ({@link #excludes}); das Modell wählt also keine Übung selbst.
 */
final class ProgramWish {

    /** Geräte im Wire-Format der Bibliothek ({@code Equipment}). */
    static final List<String> EQUIPMENT = List.of(
        "barbell",
        "ez_bar",
        "trap_bar",
        "dumbbell",
        "kettlebell",
        "cable",
        "machine",
        "cardio_machine",
        "bodyweight",
        "pull_up_bar",
        "rings",
        "suspension_trainer",
        "band",
        "medicine_ball",
        "exercise_ball",
        "foam_roller",
        "ab_wheel",
        "box",
        "rope",
        "sled",
        "strongman_implement",
        "other"
    );

    static final int MAX_TERMS = 5;

    private static final Map<Pattern, String> EQUIPMENT_WORDS = new LinkedHashMap<>();

    static {
        EQUIPMENT_WORDS.put(Pattern.compile("kurzhantel|dumbbell"), "dumbbell");
        EQUIPMENT_WORDS.put(Pattern.compile("langhantel|barbell"), "barbell");
        EQUIPMENT_WORDS.put(Pattern.compile("sz.?stange|sz.?hantel|ez.?bar|ez.?stange"), "ez_bar");
        EQUIPMENT_WORDS.put(Pattern.compile("kabel|seilzug|\\bcable"), "cable");
        EQUIPMENT_WORDS.put(Pattern.compile("maschine|machine"), "machine");
        EQUIPMENT_WORDS.put(Pattern.compile("kettlebell"), "kettlebell");
        EQUIPMENT_WORDS.put(Pattern.compile("widerstandsband|gummiband|\\bbands?\\b"), "band");
        EQUIPMENT_WORDS.put(Pattern.compile("klimmzugstange|pull.?up.?bar"), "pull_up_bar");
    }

    /** „keine Beinpresse“, „ohne Kniebeugen“, „no leg press“: das Wort nach der Verneinung. */
    private static final Pattern NEGATION = Pattern.compile(
        "(?:\\bkeine?[nrms]?|\\bohne|\\bnicht mehr|\\bno|\\bwithout|\\bavoid|\\bnot)\\s+(?:mehr\\s+)?(?:(?:der|die|das|den|the|any)\\s+)?(\\p{L}[\\p{L}-]{2,40}(?:\\s+press)?)",
        Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE
    );

    /** Wörter ohne Aussage über eine bestimmte Übung. */
    private static final Set<String> GENERIC = Set.of("ubung", "ubungen", "exercise", "exercises", "training", "geraet", "gerat", "gerate", "geraete", "mehr", "more", "so", "zu");

    private ProgramWish() {}

    /** Bedingungen; leer = nichts erkannt. */
    record Constraints(List<String> excludeTerms, Set<String> avoidEquipment, Set<String> preferEquipment) {
        static final Constraints NONE = new Constraints(List.of(), Set.of(), Set.of());

        Constraints {
            excludeTerms = List.copyOf(excludeTerms);
            avoidEquipment = Set.copyOf(avoidEquipment);
            preferEquipment = Set.copyOf(preferEquipment);
        }

        boolean isEmpty() {
            return excludeTerms.isEmpty() && avoidEquipment.isEmpty() && preferEquipment.isEmpty();
        }

        Constraints merge(Constraints other) {
            Set<String> terms = new LinkedHashSet<>(excludeTerms);
            terms.addAll(other.excludeTerms);
            Set<String> avoid = new LinkedHashSet<>(avoidEquipment);
            avoid.addAll(other.avoidEquipment);
            Set<String> prefer = new LinkedHashSet<>(preferEquipment);
            prefer.addAll(other.preferEquipment);
            prefer.removeAll(avoid);
            return new Constraints(List.copyOf(terms).subList(0, Math.min(terms.size(), MAX_TERMS * 2)), avoid, prefer);
        }
    }

    static String prompt(String wish, String language) {
        boolean en = "en".equals(language);
        return (
            (en
                ? "Extract conditions for a training program from the user's wish. excludeExercises: names or parts of names of exercises the user does not want, as written (e.g. \"leg press\"). avoidEquipment and preferEquipment: equipment from the list. Use empty lists when the wish says nothing about it.\n\nWish: "
                : "Leite aus dem Wunsch der Person Bedingungen für ein Trainingsprogramm ab. excludeExercises: Namen oder Namensteile von Übungen, die die Person nicht möchte, wie geschrieben (z. B. \"Beinpresse\"). avoidEquipment und preferEquipment: Geräte aus der Liste. Leere Listen, wenn der Wunsch dazu nichts sagt.\n\nWunsch: ") +
            wish
        );
    }

    static String format(String language) {
        return ("en".equals(language) ? "Answer ONLY with JSON: " : "Antworte NUR mit JSON: ") + "{\"excludeExercises\": [\"...\"], \"avoidEquipment\": [], \"preferEquipment\": []}";
    }

    static String schema(JsonMapper json) {
        Map<String, Object> terms = Map.of("type", "array", "maxItems", MAX_TERMS, "items", Map.of("type", "string", "maxLength", 60));
        Map<String, Object> equipment = Map.of("type", "array", "maxItems", MAX_TERMS, "items", Map.of("type", "string", "enum", EQUIPMENT));
        Map<String, Object> properties = new LinkedHashMap<>();
        properties.put("excludeExercises", terms);
        properties.put("avoidEquipment", equipment);
        properties.put("preferEquipment", equipment);
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", "object");
        schema.put("additionalProperties", false);
        schema.put("required", List.of("excludeExercises", "avoidEquipment", "preferEquipment"));
        schema.put("properties", properties);
        return json.writeValueAsString(schema);
    }

    /** Antwort des Modells, tolerant gelesen; Ungültiges entfällt. */
    static Constraints parse(String answer, JsonMapper json) {
        if (answer == null || answer.isBlank()) {
            return Constraints.NONE;
        }
        String text = answer.strip();
        int start = text.indexOf('{');
        int end = text.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return Constraints.NONE;
        }
        JsonNode root;
        try {
            root = json.readTree(text.substring(start, end + 1));
        } catch (RuntimeException e) {
            return Constraints.NONE;
        }
        List<String> terms = new ArrayList<>();
        for (JsonNode term : root.path("excludeExercises")) {
            String value = term.isString() ? normalize(term.asString()) : "";
            if (value.length() >= 3 && !GENERIC.contains(value) && terms.size() < MAX_TERMS) {
                terms.add(value);
            }
        }
        return new Constraints(terms, equipment(root.path("avoidEquipment")), equipment(root.path("preferEquipment")));
    }

    private static Set<String> equipment(JsonNode node) {
        Set<String> result = new LinkedHashSet<>();
        for (JsonNode item : node) {
            if (item.isString() && EQUIPMENT.contains(item.asString())) {
                result.add(item.asString());
            }
        }
        return result;
    }

    /** Ohne Modell: Wort nach einer Verneinung; ist es ein Gerät, wird das Gerät gemieden. */
    static Constraints fallback(String wish) {
        if (wish == null || wish.isBlank()) {
            return Constraints.NONE;
        }
        List<String> terms = new ArrayList<>();
        Set<String> avoid = new LinkedHashSet<>();
        Matcher matcher = NEGATION.matcher(wish);
        while (matcher.find() && terms.size() < MAX_TERMS) {
            String word = normalize(matcher.group(1));
            String device = device(word);
            if (device != null) {
                avoid.add(device);
            } else if (word.length() >= 3 && !GENERIC.contains(word)) {
                terms.add(word);
            }
        }
        return new Constraints(terms, avoid, Set.of());
    }

    private static String device(String word) {
        for (Map.Entry<Pattern, String> entry : EQUIPMENT_WORDS.entrySet()) {
            if (entry.getKey().matcher(word).find()) {
                return entry.getValue();
            }
        }
        return null;
    }

    /** Fällt die Übung unter die Bedingungen (Namensteil oder gemiedenes Gerät)? */
    static boolean excludes(Constraints constraints, ExerciseSummaryDto exercise) {
        if (constraints.isEmpty()) {
            return false;
        }
        if (exercise.equipment() != null && constraints.avoidEquipment().contains(exercise.equipment())) {
            return true;
        }
        if (constraints.excludeTerms().isEmpty()) {
            return false;
        }
        List<String> names = new ArrayList<>();
        names.add(normalize(exercise.nameDe()));
        names.add(normalize(exercise.nameEn()));
        if (exercise.aliases() != null) {
            exercise.aliases().forEach(alias -> names.add(normalize(alias)));
        }
        for (String term : constraints.excludeTerms()) {
            // „Beinpressen“ trifft „Beinpresse“
            String stem = term.length() > 5 && term.endsWith("n") ? term.substring(0, term.length() - 1) : term;
            for (String name : names) {
                if (!name.isEmpty() && (name.contains(term) || name.contains(stem))) {
                    return true;
                }
            }
        }
        return false;
    }

    /** Klein, ohne Akzente, ß als ss, nur Buchstaben, Ziffern und einzelne Leerzeichen. */
    static String normalize(String text) {
        if (text == null) {
            return "";
        }
        String lower = text.toLowerCase(Locale.ROOT).replace("ß", "ss");
        String plain = Normalizer.normalize(lower, Normalizer.Form.NFD).replaceAll("\\p{M}+", "");
        return plain.replaceAll("[^\\p{L}\\p{N}]+", " ").strip();
    }
}
