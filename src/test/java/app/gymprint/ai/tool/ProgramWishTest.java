package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

class ProgramWishTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static ExerciseSummaryDto exercise(String nameDe, String nameEn, String equipment, List<String> aliases) {
        return new ExerciseSummaryDto(UUID.randomUUID(), "slug", nameDe, nameEn, aliases, "strength", "squat",
            equipment, List.of("quadriceps"), "beginner", "weight_reps", List.of("weight_reps"), false, "library",
            "public", "approved");
    }

    @Test
    void fallbackReadsNegationsAndDevices() {
        ProgramWish.Constraints constraints = ProgramWish.fallback("Bitte keine Beinpresse und ohne Kurzhanteln");
        assertThat(constraints.excludeTerms()).containsExactly("beinpresse");
        assertThat(constraints.avoidEquipment()).containsExactly("dumbbell");
        assertThat(ProgramWish.fallback("no leg press please").excludeTerms()).containsExactly("leg press");
        assertThat(ProgramWish.fallback("mehr Abwechslung").isEmpty()).isTrue();
        assertThat(ProgramWish.fallback("keine Übungen mehr").isEmpty()).isTrue();
    }

    @Test
    void parseKeepsOnlyKnownEquipmentAndUsefulTerms() {
        ProgramWish.Constraints constraints = ProgramWish.parse(
            "Antwort: {\"excludeExercises\":[\"Beinpresse\",\"xx\",\"Übung\"],\"avoidEquipment\":[\"machine\",\"laser\"],"
                + "\"preferEquipment\":[\"barbell\"]}", JSON);
        assertThat(constraints.excludeTerms()).containsExactly("beinpresse");
        assertThat(constraints.avoidEquipment()).containsExactly("machine");
        assertThat(constraints.preferEquipment()).containsExactly("barbell");
        assertThat(ProgramWish.parse("kein JSON", JSON).isEmpty()).isTrue();
        assertThat(ProgramWish.parse("{kaputt", JSON).isEmpty()).isTrue();
    }

    @Test
    void excludesMatchesNamesAliasesAndAvoidedDevices() {
        ProgramWish.Constraints legPress = new ProgramWish.Constraints(List.of("beinpressen"), Set.of(), Set.of());
        assertThat(ProgramWish.excludes(legPress, exercise("Beinpresse 45°", "Leg press", "machine", List.of())))
            .isTrue();
        assertThat(ProgramWish.excludes(legPress, exercise("Kniebeuge", "Squat", "barbell", List.of()))).isFalse();
        ProgramWish.Constraints alias = new ProgramWish.Constraints(List.of("hackenschmidt"), Set.of(), Set.of());
        assertThat(ProgramWish.excludes(alias, exercise("Hack-Kniebeuge", "Hack squat", "machine",
            List.of("Hackenschmidt")))).isTrue();
        ProgramWish.Constraints machines = new ProgramWish.Constraints(List.of(), Set.of("machine"), Set.of());
        assertThat(ProgramWish.excludes(machines, exercise("Beinstrecker", "Leg extension", "machine", List.of())))
            .isTrue();
        assertThat(ProgramWish.excludes(ProgramWish.Constraints.NONE,
            exercise("Beinpresse", "Leg press", "machine", List.of()))).isFalse();
    }

    @Test
    void normalizeFoldsUmlautsAndPunctuation() {
        assertThat(ProgramWish.normalize("Fußgänger-Übung!")).isEqualTo("fussganger ubung");
        assertThat(ProgramWish.normalize(null)).isEmpty();
    }
}
