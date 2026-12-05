package app.gymprint.importexport.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.WireValue;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.json.JsonMapper;

/** Abbildungen des LOCALlift-Umzugs (#95): Muskelgruppen je Wert, Kategorien, IDs, Gewichte. */
class LocalliftMappingTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    @SuppressWarnings("unchecked")
    private static Map<String, Object> fixture() throws Exception {
        return JSON.readValue(Files.readString(Path.of("docs/formate/localift-muskelgruppen.json")), Map.class);
    }

    @SuppressWarnings("unchecked")
    static Stream<Arguments> muscles() throws Exception {
        return ((Map<String, String>) fixture().get("muscleGroups")).entrySet().stream().map(entry -> Arguments.of(entry.getKey(), entry.getValue()));
    }

    @ParameterizedTest(name = "{0} → {1}")
    @MethodSource("muscles")
    void eachLocalliftMuscleGroupMapsToANormalizedValue(String label, String expected) {
        assertThat(LocalliftMuscles.muscles(List.of(label))).containsExactly(expected);
        assertThat(Arrays.stream(MuscleGroup.values()).map(WireValue::wire)).contains(expected);
    }

    @Test
    void theTableMatchesTheSharedFile() throws Exception {
        assertThat(LocalliftMuscles.MUSCLE_LABELS).isEqualTo(fixture().get("muscleGroups"));
        assertThat(LocalliftMuscles.CATEGORY_LABELS).isEqualTo(fixture().get("categories"));
    }

    /** Alle Werte aus LOCALlift {@code public/exercises.json} (Stand 11/2026) und {@code MuscleGroup}. */
    @ParameterizedTest
    @ValueSource(
        strings = {
            "Obere Brust", "Hüftbeuger", "Trizeps", "Unterarme", "Seitliche Schultern", "Seitenrumpf", "Hüfte", "Schultern",
            "Vorderseite Oberschenkel", "Hintere Schultern", "Vordere Schultern", "Innenoberschenkel", "Piriformis", "Brachialis",
            "Untere Bauchmuskulatur", "Hamstrings", "Bizeps", "Core", "Brust", "Brustwirbelsäule", "Bauchmuskulatur", "Rücken",
            "Gesäß", "Waden", "Trapez", "Wirbelsäule", "Ganzkörper", "Unterer Rücken", "Rotatorenmanschette", "Oberschenkel",
            "chest", "back", "shoulders", "biceps", "triceps", "abs", "legs", "glutes",
        }
    )
    void everyValueLocalliftUsesIsKnown(String label) {
        assertThat(LocalliftMuscles.known(label)).as(label).isTrue();
    }

    @Test
    void spellingDoesNotMatterAndUnknownValuesFallBackToFullBody() {
        assertThat(LocalliftMuscles.muscles(List.of("RÜCKEN", "ruecken", "Gesaess", "Chest"))).containsExactly("lats", "glutes", "chest");
        assertThat(LocalliftMuscles.muscles(List.of("Unbekannt", 3))).containsExactly("full_body");
        assertThat(LocalliftMuscles.muscles(List.of())).containsExactly("full_body");
        assertThat(LocalliftMuscles.muscles(List.of("Ganzkörper"))).containsExactly("full_body");
    }

    @Test
    void categoriesComeFromLocalliftOrTheMainMuscle() throws Exception {
        @SuppressWarnings("unchecked")
        Map<String, String> categories = (Map<String, String>) fixture().get("categories");
        categories.forEach((label, category) -> {
            assertThat(LocalliftMuscles.category(label, List.of("chest"))).as(label).isEqualTo(category);
            assertThat(Arrays.stream(Category.values()).map(WireValue::wire)).contains(category);
        });
        assertThat(LocalliftMuscles.category("Arme", List.of("biceps"))).isEqualTo("pull");
        assertThat(LocalliftMuscles.category("Import", List.of("full_body"))).isEqualTo("conditioning");
        assertThat(LocalliftMuscles.category(null, List.of("quads"))).isEqualTo("legs");
        for (MuscleGroup muscle : MuscleGroup.values()) {
            String pattern = LocalliftMuscles.movementPattern(List.of(muscle.wire()));
            assertThat(Arrays.stream(MovementPattern.values()).map(WireValue::wire)).as(muscle.wire()).contains(pattern);
            String category = LocalliftMuscles.category(null, List.of(muscle.wire()));
            assertThat(Arrays.stream(Category.values()).map(WireValue::wire)).as(muscle.wire()).contains(category);
        }
    }

    @Test
    void idsAreVersionFiveAndStable() {
        UUID id = LocalliftIds.of("plan", "1732000000100-plana01");
        assertThat(id.version()).isEqualTo(5);
        assertThat(id.variant()).isEqualTo(2);
        assertThat(LocalliftIds.of("plan", "1732000000100-plana01")).isEqualTo(id);
        assertThat(LocalliftIds.of("session", "1732000000100-plana01")).as("Typ im Namen").isNotEqualTo(id);
        // Testvektor aus RFC 9562 Anhang A.4 (DNS-Namensraum, „www.example.com“)
        assertThat(LocalliftIds.v5(UUID.fromString("6ba7b810-9dad-11d1-80b4-00c04fd430c8"), "www.example.com")).isEqualTo(UUID.fromString("2ed6657d-e927-568b-95e1-2665a8aea6a2"));
    }

    @Test
    void poundsAreConvertedToKilogramsWithOneDecimal() {
        assertThat(LocalliftBackupMapping.kg(135, "lb")).isEqualTo(61.2);
        assertThat(LocalliftBackupMapping.kg(100, "lb")).isEqualTo(45.4);
        assertThat(LocalliftBackupMapping.kg(82.5, "kg")).isEqualTo(82.5);
        assertThat(LocalliftBackupMapping.kg(-1, "kg")).isNull();
        assertThat(LocalliftBackupMapping.kg("80", "kg")).isNull();
    }
}
