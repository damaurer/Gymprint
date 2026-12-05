package app.gymprint.exercise;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.exercise.domain.ReviewStatus;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

/** Die Datendatei aus docs/daten ist gültig und landet unverändert im Klassenpfad (#54). */
class ExerciseLibraryFileTest {

    static final String RESOURCE = "db/data/exercise/uebungen-grundbestand.json";

    static ExerciseLibraryFile load() throws IOException {
        try (InputStream input = ExerciseLibraryFileTest.class.getClassLoader().getResourceAsStream(RESOURCE)) {
            assertThat(input).as("Build kopiert docs/daten/uebungen-grundbestand.json").isNotNull();
            return ExerciseLibraryFile.read(input);
        }
    }

    @Test
    void theBaseStockOf13November2026IsComplete() throws IOException {
        ExerciseLibraryFile file = load();
        assertThat(file.version()).isEqualTo("2026-11-13");
        assertThat(file.exercises()).hasSize(1520);
        assertThat(file.sources()).extracting(ExerciseLibraryFile.Source::source).containsExactly("locallift", "free-exercise-db", "wger", "gymprint");
        assertThat(file.exercises()).allSatisfy(entry -> {
            assertThat(entry.source()).isNotBlank();
            assertThat(entry.license()).isNotBlank();
            assertThat(entry.reviewStatus()).isNotNull();
        });
        assertThat(file.exercises().stream().filter(e -> e.reviewStatus() == ReviewStatus.UNREVIEWED)).hasSize(1387);
        assertThat(file.exercises().stream().filter(e -> e.difficulty() == null)).as("E-57").hasSize(645);
    }

    @Test
    void theClasspathCopyEqualsTheFileInDocs() throws IOException {
        try (InputStream input = ExerciseLibraryFileTest.class.getClassLoader().getResourceAsStream(RESOURCE)) {
            assertThat(input.readAllBytes()).isEqualTo(Files.readAllBytes(Path.of("docs/daten/uebungen-grundbestand.json")));
        }
    }

    @Test
    void unknownValuesAndDuplicatesStopTheImport() {
        String valid = """
            {"id":"ex-a","nameDe":"A","nameEn":"A","category":"push","movementPattern":"horizontal_press","equipment":"barbell",
             "muscleGroups":["chest"],"difficulty":null,"trackingType":"reps_weight","allowedTrackingTypes":["reps_weight"],
             "unilateral":false,"aliases":[],"source":"gymprint","license":"eigen","reviewStatus":"ungeprueft"}
            """;
        assertThat(read(file(valid)).exercises()).hasSize(1);
        assertThatThrownBy(() -> read(file(valid.replace("\"push\"", "\"pushing\"")))).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> read(file(valid + "," + valid))).hasMessageContaining("duplicate id");
        assertThatThrownBy(() -> read(file(valid.replace("\"ex-a\"", "\"Bench Press\"")))).hasMessageContaining("invalid id");
        assertThatThrownBy(() -> read(file(valid.replace("\"allowedTrackingTypes\":[\"reps_weight\"]", "\"allowedTrackingTypes\":[\"hold_time\"]"))))
            .hasMessageContaining("tracking types");
        assertThatThrownBy(() -> read(file(valid.replace("\"gymprint\"", "\"elsewhere\"")))).hasMessageContaining("unknown source");
        assertThatThrownBy(() -> read(file(valid.replace("\"ungeprueft\"", "\"vielleicht\"")))).hasMessageContaining("reviewStatus");
    }

    private static String file(String exercises) {
        return """
            {"version":"test","quellen":[{"id":"gymprint","name":"Eigene","lizenz":"eigen"}],"exercises":[%s]}
            """.formatted(exercises);
    }

    private static ExerciseLibraryFile read(String json) {
        try {
            return ExerciseLibraryFile.read(new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }
}
