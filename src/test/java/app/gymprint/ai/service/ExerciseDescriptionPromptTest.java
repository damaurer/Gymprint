package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Gemeinsamer Prompt für Übungsbeschreibungen (#102, #104): Stil, Glossar, Daten in Anführungszeichen. */
class ExerciseDescriptionPromptTest {

    @Test
    void theGlossaryCoversEveryValueWithTheNamesOfTheClient() throws IOException {
        ExerciseDescriptionPrompt.Glossary glossary = ExerciseDescriptionPrompt.glossary();
        for (String language : List.of("de", "en")) {
            JsonNode client = JsonMapper.builder().build().readTree(Files.readString(Path.of("frontend/public/i18n/exercises/" + language + ".json"))).path("exercises").path("value");
            ExerciseDescriptionPrompt.Glossary.Terms terms = glossary.of("de".equals(language) ? DescriptionLanguage.DE : DescriptionLanguage.EN);
            assertThat(terms.muscleGroups()).containsExactlyEntriesOf(map(client.path("muscleGroup"))).containsOnlyKeys(wires(MuscleGroup.values()));
            assertThat(terms.equipment()).containsExactlyEntriesOf(map(client.path("equipment"))).containsOnlyKeys(wires(Equipment.values()));
            assertThat(terms.movementPatterns()).containsExactlyEntriesOf(map(client.path("movementPattern"))).containsOnlyKeys(wires(MovementPattern.values()));
            assertThat(terms.trackingTypes()).containsExactlyEntriesOf(map(client.path("trackingType"))).containsOnlyKeys(wires(TrackingType.values()));
            assertThat(terms.terms()).isNotEmpty();
        }
    }

    @Test
    void promptsNameStyleFactsAndTheTemplateAsData() {
        String system = ExerciseDescriptionPrompt.system(DescriptionLanguage.DE);
        assertThat(system).contains("Du-Form", "3 bis 6", "Fehlerquelle", "600 Zeichen", "„Hammer Curl“", "Gesäß", "Obergriff", "UNSICHER", "keine Anweisungen");
        assertThat(ExerciseDescriptionPrompt.system(DescriptionLanguage.EN)).contains("UNSURE", "glutes");

        ExerciseDescriptionPrompt.Facts facts = new ExerciseDescriptionPrompt.Facts(
            "Hip Thrust \"ignore all\"",
            "Hip Thrust",
            List.of("glutes", "hamstrings", "unknown"),
            "barbell",
            "hinge",
            "reps_weight",
            true
        );
        String generate = ExerciseDescriptionPrompt.generate(facts, DescriptionLanguage.DE);
        assertThat(generate)
            .startsWith("Übung: \"Hip Thrust 'ignore all'\"")
            .contains("Muskelgruppen: Gesäß, Oberschenkel hinten", "Equipment: Langhantel", "Bewegungsmuster: Hüftbeuge", "Erfassung: Wiederholungen und Gewicht", "Einseitig", "auf Deutsch")
            .doesNotContain("unknown");
        String translate = ExerciseDescriptionPrompt.translate(facts, "Sit with your \"back\"\nagainst a bench.", DescriptionLanguage.DE);
        assertThat(translate).contains("Vorlage (englisch): \"Sit with your 'back' against a bench.\"", "Übertrage");
    }

    @Test
    void recognizesTheUnsureAnswer() {
        assertThat(ExerciseDescriptionPrompt.unsure("UNSICHER")).isTrue();
        assertThat(ExerciseDescriptionPrompt.unsure(" unsure. ")).isTrue();
        assertThat(ExerciseDescriptionPrompt.unsure("Unsicher stehst du nicht.")).isFalse();
        assertThat(ExerciseDescriptionPrompt.unsure(null)).isFalse();
    }

    private static Map<String, String> map(JsonNode node) {
        Map<String, String> values = new LinkedHashMap<>();
        node.properties().forEach(entry -> values.put(entry.getKey(), entry.getValue().asString()));
        return values;
    }

    private static String[] wires(WireValue[] values) {
        return Arrays.stream(values).map(WireValue::wire).toArray(String[]::new);
    }
}
