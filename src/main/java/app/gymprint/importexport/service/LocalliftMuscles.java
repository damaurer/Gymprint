package app.gymprint.importexport.service;

import app.gymprint.exercise.domain.ExerciseSearchText;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Muskelgruppen, Kategorien und Bewegungsmuster eigener LOCALlift-Übungen (#95, docs/01 §5): LOCALlift kannte grobe
 * englische Werte ({@code chest}, {@code back}, …) und die deutschen Bezeichnungen aus {@code public/exercises.json}.
 * Die Tabelle steht auch in {@code docs/formate/localift-muskelgruppen.json}; der Plan-Import im Client
 * ({@code core/plans/plan-file.ts}) nutzt dieselbe. Kategorie und Muster leiten sich aus der ersten Muskelgruppe ab,
 * wenn die Kategorie aus LOCALlift nicht passt; die Person kann beides ändern.
 */
final class LocalliftMuscles {

    /** Werte aus LOCALlift (wie in der Datei) → normierte Muskelgruppe; nachgeschlagen über {@link #key}. */
    static final Map<String, String> MUSCLE_LABELS = labels(
        "chest", "chest",
        "back", "lats",
        "shoulders", "side_delts",
        "biceps", "biceps",
        "triceps", "triceps",
        "abs", "core",
        "legs", "quads",
        "glutes", "glutes",
        "Brust", "chest",
        "Obere Brust", "upper_chest",
        "Rücken", "lats",
        "Unterer Rücken", "lower_back",
        "Wirbelsäule", "lower_back",
        "Brustwirbelsäule", "upper_back",
        "Trapez", "traps",
        "Schultern", "side_delts",
        "Seitliche Schultern", "side_delts",
        "Vordere Schultern", "front_delts",
        "Hintere Schultern", "rear_delts",
        "Rotatorenmanschette", "rear_delts",
        "Bizeps", "biceps",
        "Brachialis", "biceps",
        "Trizeps", "triceps",
        "Unterarme", "forearms",
        "Bauch", "core",
        "Bauchmuskulatur", "core",
        "Untere Bauchmuskulatur", "core",
        "Core", "core",
        "Seitenrumpf", "obliques",
        "Hüftbeuger", "hip_flexors",
        "Beine", "quads",
        "Oberschenkel", "quads",
        "Vorderseite Oberschenkel", "quads",
        "Hamstrings", "hamstrings",
        "Innenoberschenkel", "adductors",
        "Gesäß", "glutes",
        "Hüfte", "glutes",
        "Piriformis", "glutes",
        "Waden", "calves",
        "Ganzkörper", "full_body"
    );

    private static final Map<String, String> MUSCLES = keyed(MUSCLE_LABELS);

    /** Kategorien aus LOCALlift (deutsch); „Arme“, „Schultern“ und „Import“ folgen der Muskelgruppe. */
    static final Map<String, String> CATEGORY_LABELS = labels(
        "Drücken", "push",
        "Ziehen", "pull",
        "Beine", "legs",
        "Hinge", "hinge",
        "Core", "core",
        "Olympisch", "olympic",
        "Kettlebell", "kettlebell",
        "Calisthenics", "calisthenics",
        "Cardio", "conditioning",
        "Mobilität", "mobility"
    );

    private static final Map<String, String> CATEGORIES = keyed(CATEGORY_LABELS);

    /** Kategorie und Bewegungsmuster je Hauptmuskelgruppe. */
    private static final Map<String, List<String>> BY_MUSCLE = Map.ofEntries(
        Map.entry("chest", List.of("push", "horizontal_press")),
        Map.entry("upper_chest", List.of("push", "horizontal_press")),
        Map.entry("front_delts", List.of("push", "vertical_press")),
        Map.entry("side_delts", List.of("push", "vertical_press")),
        Map.entry("triceps", List.of("push", "elbow_extension")),
        Map.entry("rear_delts", List.of("pull", "shoulder_raise")),
        Map.entry("traps", List.of("pull", "shoulder_raise")),
        Map.entry("lats", List.of("pull", "horizontal_pull")),
        Map.entry("upper_back", List.of("pull", "horizontal_pull")),
        Map.entry("biceps", List.of("pull", "elbow_flexion")),
        Map.entry("forearms", List.of("pull", "elbow_flexion")),
        Map.entry("quads", List.of("legs", "squat")),
        Map.entry("hamstrings", List.of("legs", "knee_flexion")),
        Map.entry("glutes", List.of("legs", "hinge")),
        Map.entry("calves", List.of("legs", "calf_raise")),
        Map.entry("adductors", List.of("legs", "hip_adduction")),
        Map.entry("abductors", List.of("legs", "hip_abduction")),
        Map.entry("lower_back", List.of("hinge", "hinge")),
        Map.entry("core", List.of("core", "core_flexion")),
        Map.entry("hip_flexors", List.of("core", "core_flexion")),
        Map.entry("obliques", List.of("core", "rotation")),
        Map.entry("full_body", List.of("conditioning", "cardio"))
    );

    private static final List<String> FALLBACK = List.of("conditioning", "mobility");

    private LocalliftMuscles() {}

    private static Map<String, String> labels(String... pairs) {
        Map<String, String> result = new java.util.LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            result.put(pairs[i], pairs[i + 1]);
        }
        return java.util.Collections.unmodifiableMap(result);
    }

    private static Map<String, String> keyed(Map<String, String> labels) {
        Map<String, String> result = new java.util.HashMap<>();
        labels.forEach((label, value) -> {
            if (result.put(key(label), value) != null) {
                throw new IllegalStateException("Doppelter Schlüssel " + label);
            }
        });
        return Map.copyOf(result);
    }

    static String key(String value) {
        return value == null ? "" : ExerciseSearchText.normalize(value).replace(" ", "");
    }

    /**
     * Normierte Muskelgruppen in Reihenfolge, ohne Doppelte; unbekannte Werte fallen weg (höchstens acht). Bleibt
     * nichts übrig, {@code full_body}.
     */
    static List<String> muscles(List<?> values) {
        Set<String> result = new LinkedHashSet<>();
        for (Object value : values) {
            if (value instanceof String text) {
                String muscle = MUSCLES.get(key(text));
                if (muscle != null) {
                    result.add(muscle);
                }
            }
        }
        // Gymprint verlangt mindestens eine Muskelgruppe; ohne Angabe (z. B. Platzhalter) „Ganzkörper“
        return result.isEmpty() ? List.of("full_body") : result.stream().limit(8).toList();
    }

    /** Kennt die Tabelle diesen Wert? */
    static boolean known(String value) {
        return MUSCLES.containsKey(key(value));
    }

    /** Kategorie: die aus LOCALlift, wenn sie passt, sonst aus der Hauptmuskelgruppe. */
    static String category(Object category, List<String> muscles) {
        String mapped = category instanceof String text ? CATEGORIES.get(key(text)) : null;
        return Objects.requireNonNullElseGet(mapped, () -> byMuscle(muscles).get(0));
    }

    static String movementPattern(List<String> muscles) {
        return byMuscle(muscles).get(1);
    }

    private static List<String> byMuscle(List<String> muscles) {
        return muscles.isEmpty() ? FALLBACK : BY_MUSCLE.getOrDefault(muscles.getFirst(), FALLBACK);
    }
}
