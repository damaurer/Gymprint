package app.gymprint.ai.batch;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.service.importer.ExerciseLibraryFile;
import app.gymprint.exercise.domain.DescriptionGap;
import app.gymprint.exercise.domain.DescriptionOrigin;
import java.io.ByteArrayInputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** Stapellauf für fehlende Beschreibungen (#104): Fälle, Prüfungen, Fortsetzen, Ratenbegrenzung, Schätzung. */
class LibraryDescriptionBatchTest {

    static final LocalDate TODAY = LocalDate.of(2026, 11, 28);

    static final String DE =
        "Leg dich rücklings auf die Bank und greif die Stange etwas breiter als schulterbreit. Senk sie kontrolliert zur Brust und drück sie wieder nach oben. Achte darauf, dass die Schulterblätter zurück und unten bleiben.";

    static final String EN =
        "Lie on your back on the bench and grip the bar slightly wider than shoulder-width. Lower it to your chest with control and press it back up. Avoid letting your shoulder blades lose tension.";

    static final String FILE = """
        {
         "version": "2026-11-13",
         "quellen": [
          {"id": "free-exercise-db", "name": "free", "lizenz": "Unlicense"},
          {"id": "locallift", "name": "LOCALlift", "lizenz": "eigen"},
          {"id": "wger", "name": "wger", "lizenz": "CC-BY-SA"}
         ],
         "exercises": [
          %s
         ]
        }""";

    static String exercise(String id, String nameDe, String source, String de, String en) {
        return """
            {"id": "%s", "nameDe": "%s", "nameEn": "%s", "category": "push", "movementPattern": "horizontal_press", "equipment": "barbell",
             "muscleGroups": ["chest", "triceps"], "trackingType": "reps_weight", "allowedTrackingTypes": ["reps_weight"], "unilateral": false,
             "descriptionDe": %s, "descriptionEn": %s, "aliases": [], "source": "%s", "license": "x", "reviewStatus": "ungeprueft"}
            """.formatted(id, nameDe, nameDe, quote(de), quote(en), source);
    }

    private static String quote(String text) {
        return text == null ? "null" : "\"" + text + "\"";
    }

    @TempDir
    Path dir;

    /** Antwortet je nach Übung und Sprache; zählt Aufrufe. */
    static final class FakeModel implements LibraryDescriptionBatch.Model {

        final List<String> prompts = new ArrayList<>();

        @Override
        public LibraryDescriptionBatch.Answer call(String system, String user) {
            prompts.add(user);
            boolean english = system.startsWith("You write");
            String text;
            if (user.contains("Zwiebelturm")) {
                text = "UNSICHER";
            } else if (user.contains("Kaputtes")) {
                text = "<b>Bad</b>";
            } else {
                text = english ? EN : DE;
            }
            return new LibraryDescriptionBatch.Answer(text, 300, 80);
        }
    }

    private Path input() throws Exception {
        Path file = dir.resolve("uebungen.json");
        String exercises = String.join(
            ",\n",
            exercise("ex-a", "Bankdrücken eng", "free-exercise-db", null, EN),
            exercise("ex-b", "Bankdrücken breit", "locallift", DE, null),
            exercise("ex-c", "Bankdrücken schräg", "wger", null, null),
            exercise("ex-d", "Zwiebelturm", "wger", null, null),
            exercise("ex-e", "Kaputtes Drücken", "wger", null, null),
            exercise("ex-f", "Fertiges Drücken", "locallift", DE, EN)
        );
        Files.writeString(file, LibraryJson.format(LibraryJson.parse(FILE.formatted(exercises))));
        return file;
    }

    private LibraryDescriptionBatch.Options options(Path input, int limit, boolean estimate) {
        return new LibraryDescriptionBatch.Options(
            input,
            dir.resolve("out.json"),
            dir.resolve("state.jsonl"),
            dir.resolve("report.md"),
            limit,
            120,
            2.0,
            6.0,
            estimate,
            TODAY
        );
    }

    @Test
    void translatesGeneratesAndMarksGapsThenResumesWithoutCalls() throws Exception {
        Path input = input();
        FakeModel model = new FakeModel();
        List<Duration> waits = new ArrayList<>();
        LibraryDescriptionBatch.Summary summary = new LibraryDescriptionBatch(model, waits::add).run(options(input, 0, false));

        assertThat(summary.candidates()).isEqualTo(5);
        assertThat(summary.processed()).isEqualTo(5);
        assertThat(summary.translated()).isEqualTo(2);
        assertThat(summary.generated()).isEqualTo(1);
        assertThat(summary.ambiguous()).isEqualTo(1);
        assertThat(summary.failed()).isEqualTo(1);
        // a, b: je 1; c: 2; d: 1 (unsicher); e: 2 (zweiter Versuch)
        assertThat(model.prompts).hasSize(7);
        assertThat(summary.calls()).isEqualTo(7);
        assertThat(summary.promptTokens()).isEqualTo(7 * 300);
        assertThat(summary.completionTokens()).isEqualTo(7 * 80);
        assertThat(summary.cost()).isEqualTo(7 * 300 / 1e6 * 2.0 + 7 * 80 / 1e6 * 6.0);
        // Mindestabstand 500 ms bei 120 Aufrufen je Minute
        assertThat(waits).isNotEmpty().allSatisfy(wait -> assertThat(wait).isLessThanOrEqualTo(Duration.ofMillis(500)));
        // Vorlage und Fakten im Prompt, wger ohne fremde Texte
        assertThat(model.prompts.getFirst()).contains("Vorlage (englisch): \"" + EN + "\"", "Muskelgruppen: Brust, Trizeps");

        ObjectNode out = LibraryJson.read(dir.resolve("out.json"));
        assertThat(out.path("version").asString()).isEqualTo("2026-11-28");
        JsonNode a = byId(out, "ex-a");
        assertThat(a.path("descriptionDe").asString()).isEqualTo(DE);
        assertThat(a.path("descriptionDeSource").asString()).isEqualTo("uebersetzt");
        assertThat(a.path("descriptionDeDate").asString()).isEqualTo("2026-11-28");
        assertThat(a.has("descriptionEnSource")).isFalse();
        assertThat(byId(out, "ex-b").path("descriptionEnSource").asString()).isEqualTo("uebersetzt");
        JsonNode c = byId(out, "ex-c");
        assertThat(c.path("descriptionDeSource").asString()).isEqualTo("generiert");
        assertThat(c.path("descriptionEnSource").asString()).isEqualTo("generiert");
        assertThat(byId(out, "ex-d").path("descriptionGap").asString()).isEqualTo("unsicher");
        assertThat(byId(out, "ex-d").path("descriptionDe").isNull()).isTrue();
        assertThat(byId(out, "ex-e").path("descriptionGap").asString()).isEqualTo("pruefung");
        assertThat(byId(out, "ex-f").has("descriptionDeSource")).isFalse();

        // Die neue Fassung ist für den Import gültig
        ExerciseLibraryFile parsed = ExerciseLibraryFile.read(new ByteArrayInputStream(Files.readAllBytes(dir.resolve("out.json"))));
        ExerciseLibraryFile.Entry entryC = parsed.exercises().stream().filter(e -> e.slug().equals("ex-c")).findFirst().orElseThrow();
        assertThat(entryC.descriptionDeOrigin()).isEqualTo(DescriptionOrigin.GENERATED);
        assertThat(parsed.exercises().stream().filter(e -> e.slug().equals("ex-d")).findFirst().orElseThrow().descriptionGap())
            .isEqualTo(DescriptionGap.AMBIGUOUS);

        // Bericht mit Kosten und Stichproben, ohne Prompts
        String report = Files.readString(dir.resolve("report.md"));
        assertThat(report).contains("Kosten dieses Laufs", "Stichproben", "Bankdrücken eng", "de (uebersetzt): " + DE, "Lücke: pruefung (length, language, html)");

        // Zweiter Lauf über die Ausgabe: alles übernommen, kein Aufruf, Datei gleich
        String before = Files.readString(dir.resolve("out.json"));
        FakeModel again = new FakeModel();
        LibraryDescriptionBatch.Summary second = new LibraryDescriptionBatch(again, duration -> {}).run(options(input, 0, false));
        assertThat(again.prompts).isEmpty();
        assertThat(second.reused()).isEqualTo(5);
        assertThat(Files.readString(dir.resolve("out.json"))).isEqualTo(before);
    }

    @Test
    void aLimitedRunStopsAndTheNextOneContinues() throws Exception {
        Path input = input();
        FakeModel first = new FakeModel();
        LibraryDescriptionBatch.Summary summary = new LibraryDescriptionBatch(first, duration -> {}).run(options(input, 2, false));
        assertThat(summary.processed()).isEqualTo(2);
        assertThat(summary.remaining()).isEqualTo(3);
        assertThat(summary.estimatedCostAll()).isGreaterThan(summary.cost());
        assertThat(Files.readAllLines(dir.resolve("state.jsonl"))).hasSize(2);

        // Abbruch mitten in einer Zeile: die Übung läuft erneut
        Files.writeString(dir.resolve("state.jsonl"), "{\"slug\":\"ex-c\",\"ha", java.nio.file.StandardOpenOption.APPEND);
        FakeModel second = new FakeModel();
        LibraryDescriptionBatch.Summary rest = new LibraryDescriptionBatch(second, duration -> {}).run(options(input, 0, false));
        assertThat(rest.reused()).isEqualTo(2);
        assertThat(rest.processed()).isEqualTo(3);
        assertThat(second.prompts).noneMatch(prompt -> prompt.contains("Bankdrücken eng") || prompt.contains("Bankdrücken breit"));
    }

    @Test
    void theEstimateCallsNothingAndWritesOnlyTheReport() throws Exception {
        Path input = input();
        FakeModel model = new FakeModel();
        LibraryDescriptionBatch.Summary summary = new LibraryDescriptionBatch(model, duration -> {}).run(options(input, 0, true));
        assertThat(model.prompts).isEmpty();
        assertThat(summary.calls()).isEqualTo(2 + 3 * 2);
        assertThat(summary.promptTokens()).isPositive();
        assertThat(summary.completionTokens()).isEqualTo(8L * LibraryDescriptionBatch.ESTIMATED_COMPLETION_TOKENS);
        assertThat(summary.estimatedCostAll()).isPositive();
        assertThat(Files.exists(dir.resolve("out.json"))).isFalse();
        assertThat(Files.exists(dir.resolve("state.jsonl"))).isFalse();
        assertThat(Files.readString(dir.resolve("report.md"))).contains("Schätzung", "Kosten für alle");
    }

    @Test
    void theFileKeepsItsFormat() throws Exception {
        String file = Files.readString(Path.of("docs/daten/uebungen-grundbestand.json"));
        assertThat(LibraryJson.format(LibraryJson.parse(file))).isEqualTo(file);
    }

    @Test
    void theInputHashIgnoresOwnResults() throws Exception {
        ObjectNode exercise = (ObjectNode) LibraryJson.parse(FILE.formatted(exercise("ex-a", "A", "free-exercise-db", null, EN))).path("exercises").get(0);
        String hash = LibraryDescriptionBatch.hash(exercise);
        exercise.put("descriptionDe", DE);
        exercise.put("descriptionDeSource", "uebersetzt");
        assertThat(LibraryDescriptionBatch.hash(exercise)).isEqualTo(hash);
        exercise.put("descriptionEn", "Changed source text.");
        assertThat(LibraryDescriptionBatch.hash(exercise)).isNotEqualTo(hash);
    }

    @Test
    void aClosedGapLeavesTheFile() throws Exception {
        ObjectNode root = LibraryJson.parse(FILE.formatted(exercise("ex-d", "Zwiebelturm", "wger", null, null)));
        ObjectNode exercise = (ObjectNode) root.path("exercises").get(0);
        exercise.put("descriptionGap", "unsicher");
        String hash = LibraryDescriptionBatch.hash(exercise);
        LibraryDescriptionBatch.Outcome outcome = new LibraryDescriptionBatch.Outcome(
            "ex-d",
            hash,
            new LibraryDescriptionBatch.Text(DE, DescriptionOrigin.GENERATED),
            new LibraryDescriptionBatch.Text(EN, DescriptionOrigin.GENERATED),
            null,
            List.of(),
            0,
            0
        );

        assertThat(LibraryDescriptionBatch.apply(root, java.util.Map.of("ex-d", outcome), TODAY)).isEqualTo(1);

        assertThat(exercise.has("descriptionGap")).isFalse();
        assertThat(exercise.path("descriptionDeSource").asString()).isEqualTo("generiert");
    }

    private static JsonNode byId(JsonNode root, String id) {
        for (JsonNode node : root.path("exercises")) {
            if (node.path("id").asString().equals(id)) {
                return node;
            }
        }
        throw new AssertionError(id);
    }
}
