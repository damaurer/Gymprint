package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Tolerantes Lesen und Prompt der Befehlsauswertung (#113). */
class VoiceCommandPromptTest {

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void readsOneIntentWithValues() {
        VoiceInterpretation result = VoiceCommandPrompt.parse(
            "```json\n{\"intent\":\"correct\",\"values\":[{\"value\":7,\"kind\":\"reps\",\"unit\":null}],\"confidence\":0.9}\n```",
            json
        );
        assertThat(result.intent()).isEqualTo("correct");
        assertThat(result.values()).containsExactly(new VoiceInterpretation.Value(7, "reps", null));
        assertThat(result.confidence()).isEqualTo(0.9);
    }

    @Test
    void unknownOrIncompleteIntentsBecomeNone() {
        assertThat(VoiceCommandPrompt.parse("kein json", json)).isEqualTo(VoiceInterpretation.NONE);
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"dance\"}", json).intent()).isEqualTo("none");
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"set\",\"values\":[]}", json).intent()).isEqualTo("none");
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"extendRest\",\"seconds\":99999}", json).intent()).isEqualTo("none");
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"ask\",\"question\":\"weather\"}", json).intent()).isEqualTo("none");
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"equipment\",\"name\":\"Sitz\"}", json).intent()).isEqualTo("none");
        assertThat(VoiceCommandPrompt.parse("{\"intent\":\"side\",\"side\":\"up\",\"values\":[{\"value\":3}]}", json).intent()).isEqualTo("none");
    }

    @Test
    void dropsValuesOutsideTheRangesAndUnknownKinds() {
        VoiceInterpretation result = VoiceCommandPrompt.parse(
            "{\"intent\":\"set\",\"values\":[{\"value\":1e9},{\"value\":\"8\"},{\"value\":82.5,\"kind\":\"KG?\",\"unit\":\"KG\"},{\"value\":-2,\"kind\":\"reps\"}],\"confidence\":7}",
            json
        );
        assertThat(result.values()).containsExactly(new VoiceInterpretation.Value(82.5, null, "kg"), new VoiceInterpretation.Value(-2, "reps", null));
        assertThat(result.confidence()).isEqualTo(1);
    }

    @Test
    void keepsOnlyTheFieldsOfTheIntent() {
        VoiceInterpretation skip = VoiceCommandPrompt.parse("{\"intent\":\"skip\",\"seconds\":30,\"side\":\"left\",\"planned\":true}", json);
        assertThat(skip.reason()).isEqualTo("other");
        assertThat(skip.seconds()).isNull();
        assertThat(skip.side()).isNull();
        assertThat(skip.planned()).isFalse();
        VoiceInterpretation equipment = VoiceCommandPrompt.parse("{\"intent\":\"equipment\",\"name\":\"  Sitzhöhe  \",\"setting\":\"" + "9".repeat(30) + "\"}", json);
        assertThat(equipment.name()).isEqualTo("Sitzhöhe");
        assertThat(equipment.setting()).hasSize(VoiceCommandPrompt.MAX_SETTING);
    }

    @Test
    void promptNamesTheContextWithoutUnknownFields() {
        Map<String, Double> last = new LinkedHashMap<>();
        last.put("reps", 8.0);
        last.put("weightKg", 82.5);
        last.put("secret", 1.0);
        VoiceInterpretService.Request request = new VoiceInterpretService.Request(
            "das waren sieben",
            "de",
            null,
            "reps_weight",
            3,
            4,
            null,
            Map.of("reps", 8.0),
            null,
            last,
            "kg",
            List.of("Sitz"),
            true,
            40,
            false
        );
        String user = VoiceCommandPrompt.user(request, "Bankdrücken (barbell-bench-press)", "das waren sieben");
        assertThat(user)
            .contains("Exercise: Bankdrücken (barbell-bench-press)")
            .contains("Set: 3 of 4")
            .contains("Last set: reps=8, weightKg=82.5")
            .contains("Machine settings: Sitz")
            .contains("Rest running: 40 s left")
            .doesNotContain("secret")
            .doesNotContain("Open question")
            .endsWith("Said: \"das waren sieben\"");
    }

    @Test
    void schemaListsEveryIntent() {
        String schema = VoiceCommandPrompt.schema(json);
        VoiceCommandPrompt.INTENTS.forEach(intent -> assertThat(schema).contains("\"" + intent + "\""));
    }
}
