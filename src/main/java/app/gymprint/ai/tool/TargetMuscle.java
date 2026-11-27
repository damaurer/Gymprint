package app.gymprint.ai.tool;

import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;

/**
 * Grobe Muskelgruppe einer Planposition (#100, docs/01 §5), wie die Filter der App ({@code MUSCLE_FILTERS} im Client):
 * je mit den feinen Gruppen der Bibliothek, die sie zusammenfasst. Die erste Muskelgruppe einer Übung ist ihre
 * Hauptmuskelgruppe.
 */
enum TargetMuscle {
    CHEST("Brust", "chest", true, "chest", "upper_chest"),
    BACK("Rücken", "back", true, "lats", "upper_back", "traps", "lower_back"),
    SHOULDERS("Schultern", "shoulders", true, "front_delts", "side_delts", "rear_delts"),
    BICEPS("Bizeps", "biceps", false, "biceps"),
    TRICEPS("Trizeps", "triceps", false, "triceps"),
    ABS("Bauch", "abs", false, "core", "obliques", "hip_flexors"),
    LEGS("Beine", "legs", true, "quads", "hamstrings", "calves", "adductors", "abductors"),
    GLUTES("Gesäß", "glutes", true, "glutes");

    private final String german;
    private final String key;
    private final boolean large;
    private final Set<String> fine;

    TargetMuscle(String german, String key, boolean large, String... fine) {
        this.german = german;
        this.key = key;
        this.large = large;
        this.fine = Set.of(fine);
    }

    /** Schlüssel im Werkzeugschema und in den Positionsnamen ({@code chest}). */
    String key() {
        return key;
    }

    /** Name in der Sprache des Laufs. */
    String label(String language) {
        return "en".equals(language) ? key : german;
    }

    /** Große Gruppe: die erste Position bekommt eine Grundübung (FR-07). */
    boolean large() {
        return large;
    }

    /** Feine Muskelgruppen der Bibliothek. */
    Set<String> fine() {
        return fine;
    }

    /** Trainiert die Übung diese Gruppe als Hauptmuskelgruppe? */
    boolean primary(List<String> muscleGroups) {
        return !muscleGroups.isEmpty() && fine.contains(muscleGroups.getFirst());
    }

    /** Trainiert die Übung diese Gruppe überhaupt? */
    boolean trains(List<String> muscleGroups) {
        return muscleGroups.stream().anyMatch(fine::contains);
    }

    static List<String> keys() {
        return java.util.Arrays.stream(values()).map(TargetMuscle::key).toList();
    }

    /** Grobe Gruppe zu einem Wert des Modells: Schlüssel, deutscher Name oder feine Gruppe ({@code quads} → Beine). */
    static Optional<TargetMuscle> parse(String value) {
        if (value == null) {
            return Optional.empty();
        }
        String text = value.strip().toLowerCase(Locale.ROOT).replace('-', '_').replace(' ', '_');
        for (TargetMuscle muscle : values()) {
            if (muscle.key.equals(text) || muscle.german.toLowerCase(Locale.ROOT).equals(text) || muscle.fine.contains(text)) {
                return Optional.of(muscle);
            }
        }
        return switch (text) {
            case "core", "abdominals", "abdomen", "bauchmuskeln" -> Optional.of(ABS);
            case "shoulder", "delts", "schulter" -> Optional.of(SHOULDERS);
            case "quadriceps", "oberschenkel", "hamstring", "waden" -> Optional.of(LEGS);
            case "glute", "po", "gesaess" -> Optional.of(GLUTES);
            case "ruecken", "lat" -> Optional.of(BACK);
            default -> Optional.empty();
        };
    }
}
