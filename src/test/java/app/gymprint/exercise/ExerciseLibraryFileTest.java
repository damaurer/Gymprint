package app.gymprint.exercise;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Difficulty;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.ReviewStatus;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import app.gymprint.exercise.domain.DescriptionGap;
import app.gymprint.exercise.domain.DescriptionOrigin;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Die Datendatei aus docs/daten ist gültig und landet unverändert im Klassenpfad (#54). */
class ExerciseLibraryFileTest {

    static final String RESOURCE = "db/data/exercise/uebungen-grundbestand.json";

    static ExerciseLibraryFile load() throws IOException {
        try (InputStream input = ExerciseLibraryFileTest.class.getClassLoader().getResourceAsStream(RESOURCE)) {
            assertThat(input).as("Build kopiert docs/daten/uebungen-grundbestand.json").isNotNull();
            return ExerciseLibraryFile.read(input);
        }
    }

    /** Das Schema der Übungsdatei (#57) nennt genau die Werte der Enums, die der Import annimmt. */
    @Test
    void theSchemaListsExactlyTheValuesTheImportAccepts() throws IOException {
        JsonNode schema = JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/uebungen-grundbestand.schema.json")));
        JsonNode exercise = schema.get("properties").get("exercises").get("items").get("properties");
        assertThat(values(exercise.get("category").get("enum"))).containsExactlyElementsOf(wires(Category.values()));
        assertThat(values(exercise.get("movementPattern").get("enum"))).containsExactlyElementsOf(wires(MovementPattern.values()));
        assertThat(values(exercise.get("equipment").get("enum"))).containsExactlyElementsOf(wires(Equipment.values()));
        assertThat(values(exercise.get("muscleGroups").get("items").get("enum"))).containsExactlyElementsOf(wires(MuscleGroup.values()));
        assertThat(values(exercise.get("trackingType").get("enum"))).containsExactlyElementsOf(wires(TrackingType.values()));
        assertThat(values(exercise.get("difficulty").get("enum"))).containsExactlyElementsOf(wires(Difficulty.values()));
        JsonNode required = schema.get("properties").get("exercises").get("items").get("required");
        assertThat(values(required)).contains("id", "nameDe", "nameEn", "muscleGroups", "trackingType", "allowedTrackingTypes", "source", "license", "reviewStatus");
    }

    private static List<String> values(JsonNode array) {
        return array.valueStream().filter(node -> !node.isNull()).map(JsonNode::asString).toList();
    }

    private static List<String> wires(WireValue[] values) {
        return Arrays.stream(values).map(WireValue::wire).toList();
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

    /** Herkunft je Text (#104, ADR 0077): Standard „quelle“, nie Texte aus wger (E-55), keine Herkunft ohne Text. */
    @Test
    void descriptionsCarryTheirOriginAndWgerHasNoForeignTexts() {
        String base = """
            {"id":"ex-a","nameDe":"A","nameEn":"A","category":"push","movementPattern":"horizontal_press","equipment":"barbell",
             "muscleGroups":["chest"],"trackingType":"reps_weight","allowedTrackingTypes":["reps_weight"],
             "source":"%s","license":"eigen","reviewStatus":"ungeprueft"%s}
            """;
        ExerciseLibraryFile.Entry plain = read(file(base.formatted("gymprint", ",\"descriptionEn\":\"Push it.\""))).exercises().getFirst();
        assertThat(plain.descriptionEnOrigin()).isEqualTo(DescriptionOrigin.SOURCE);
        assertThat(plain.descriptionDeOrigin()).isNull();

        ExerciseLibraryFile.Entry translated = read(
            file(base.formatted("gymprint", ",\"descriptionDe\":\"Drück.\",\"descriptionDeSource\":\"uebersetzt\",\"descriptionDeDate\":\"2026-11-28\",\"descriptionGap\":\"unsicher\""))
        ).exercises().getFirst();
        assertThat(translated.descriptionDeOrigin()).isEqualTo(DescriptionOrigin.TRANSLATED);
        assertThat(translated.descriptionGap()).isEqualTo(DescriptionGap.AMBIGUOUS);

        String wger = """
            {"version":"test","quellen":[{"id":"wger","name":"wger","lizenz":"CC-BY-SA"}],"exercises":[%s]}
            """;
        assertThatThrownBy(() -> read(wger.formatted(base.formatted("wger", ",\"descriptionEn\":\"Foreign text.\""))))
            .hasMessageContaining("wger description");
        assertThat(read(wger.formatted(base.formatted("wger", ",\"descriptionEn\":\"Own text.\",\"descriptionEnSource\":\"generiert\""))).exercises())
            .hasSize(1);
        assertThatThrownBy(() -> read(file(base.formatted("gymprint", ",\"descriptionDeSource\":\"uebersetzt\""))))
            .hasMessageContaining("without text");
        assertThatThrownBy(() -> read(file(base.formatted("gymprint", ",\"descriptionDe\":\"X\",\"descriptionDeSource\":\"geraten\""))))
            .isInstanceOf(IllegalArgumentException.class);
    }

    /** Die Datei hat keine Texte aus wger (E-55), und das Schema kennt die Felder zur Herkunft (#104). */
    @Test
    void theFileHasNoWgerTextsAndTheSchemaKnowsTheOriginFields() throws IOException {
        assertThat(load().exercises().stream().filter(e -> e.source().equals("wger")))
            .allSatisfy(e -> {
                assertThat(e.descriptionDeOrigin()).isNotEqualTo(DescriptionOrigin.SOURCE);
                assertThat(e.descriptionEnOrigin()).isNotEqualTo(DescriptionOrigin.SOURCE);
            });
        JsonNode schema = JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/uebungen-grundbestand.schema.json")));
        JsonNode exercise = schema.get("properties").get("exercises").get("items").get("properties");
        List<String> origins = Arrays.stream(DescriptionOrigin.values()).map(DescriptionOrigin::fileValue).toList();
        assertThat(values(exercise.get("descriptionDeSource").get("enum"))).containsExactlyElementsOf(origins);
        assertThat(values(exercise.get("descriptionEnSource").get("enum"))).containsExactlyElementsOf(origins);
        assertThat(values(exercise.get("descriptionGap").get("enum")))
            .containsExactlyElementsOf(Arrays.stream(DescriptionGap.values()).map(DescriptionGap::fileValue).toList());
        assertThat(exercise.has("descriptionDeDate")).isTrue();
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
