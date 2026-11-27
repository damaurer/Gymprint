package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Textprotokoll (#99), Fälle aus LOCALlift {@code src/tests/agent.test.ts} („extractToolCall“) und mehr. */
class ToolCallTextTest {

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void parsesAProperlyTaggedToolCall() {
        assertThat(ToolCallText.extract("<tool_call>{\"name\": \"get_exercise_library\", \"arguments\": {}}</tool_call>", json)).contains(new ToolCallText.Call("get_exercise_library", "{}"));
    }

    @Test
    void parsesAnOpeningTagWithoutClose() {
        assertThat(ToolCallText.extract("<tool_call>{\"name\":\"get_existing_plans\",\"arguments\":{}}", json)).contains(new ToolCallText.Call("get_existing_plans", "{}"));
    }

    @Test
    void parsesAToolCallInAJsonFence() {
        String text = "```json\n{\"name\": \"get_exercise_library\", \"arguments\": {\"query\": \"squat\"}}\n```";
        assertThat(ToolCallText.extract(text, json)).contains(new ToolCallText.Call("get_exercise_library", "{\"query\":\"squat\"}"));
    }

    @Test
    void parsesBareJsonWithoutWrapper() {
        assertThat(ToolCallText.extract("{\"name\":\"add_exercise_to_plan\",\"arguments\":{\"planId\":\"P1\",\"exerciseId\":\"U1\"}}", json)).contains(
            new ToolCallText.Call("add_exercise_to_plan", "{\"planId\":\"P1\",\"exerciseId\":\"U1\"}")
        );
    }

    @Test
    void defaultsMissingArgumentsToAnEmptyObject() {
        assertThat(ToolCallText.extract("{\"name\":\"get_existing_plans\"}", json)).contains(new ToolCallText.Call("get_existing_plans", "{}"));
    }

    @Test
    void acceptsArgumentsAsJsonText() {
        assertThat(ToolCallText.extract("{\"name\":\"get_workout_history\",\"arguments\":\"{\\\"limit\\\":3}\"}", json)).contains(new ToolCallText.Call("get_workout_history", "{\"limit\":3}"));
    }

    @Test
    void handlesNestedBracesAndBracesInStrings() {
        assertThat(ToolCallText.extract("{\"name\":\"add_exercise_to_plan\",\"arguments\":{\"planId\":\"P1\",\"sets\":[{\"reps\":8}]}}", json))
            .map(ToolCallText.Call::arguments)
            .contains("{\"planId\":\"P1\",\"sets\":[{\"reps\":8}]}");
        assertThat(ToolCallText.extract("{\"name\":\"create_exercise\",\"arguments\":{\"name\":\"Plan {A} \\\"x\\\"\"}}", json))
            .map(ToolCallText.Call::arguments)
            .contains("{\"name\":\"Plan {A} \\\"x\\\"\"}");
    }

    @Test
    void stopsAtTheEndOfTurnMarker() {
        assertThat(ToolCallText.extract("<tool_call>{\"name\":\"get_existing_plans\"}<|im_end|>noise", json)).isPresent();
        assertThat(ToolCallText.beforeEndOfTurn("Antwort.<|im_end|><|im_start|>user")).isEqualTo("Antwort.");
    }

    @Test
    void returnsNothingForProseOrTruncatedJson() {
        assertThat(ToolCallText.extract("Das ist nur eine normale Antwort ohne Tool.", json)).isEmpty();
        assertThat(ToolCallText.extract("{\"name\":\"create_workout_plan\",\"arguments\":{\"name\":\"Pu", json)).isEmpty();
        assertThat(ToolCallText.extract("{\"tool\":\"x\"}", json)).isEmpty();
        assertThat(ToolCallText.extract("", json)).isEmpty();
    }

    @Test
    void findsTheStartOfACallInEveryShape() {
        assertThat(ToolCallText.toolStart("Moment <tool_call>{")).isEqualTo(7);
        assertThat(ToolCallText.toolStart("Hier:\n```json")).isEqualTo(6);
        assertThat(ToolCallText.toolStart("  {\"name\"")).isEqualTo(2);
        assertThat(ToolCallText.toolStart("Mach {3} Sätze")).isEqualTo(-1);
        assertThat(ToolCallText.complete("<tool_call>{\"name\":\"a\"}", 0)).isTrue();
        assertThat(ToolCallText.complete("<tool_call>{\"name\":\"a", 0)).isFalse();
    }

    @Test
    void holdsBackWhatCouldBecomeAMarker() {
        assertThat(ToolCallText.pendingMarker("Gut <tool_")).isEqualTo(6);
        assertThat(ToolCallText.pendingMarker("Gut <|im")).isEqualTo(4);
        assertThat(ToolCallText.pendingMarker("Gut ``")).isEqualTo(2);
        assertThat(ToolCallText.pendingMarker("Gut.")).isZero();
    }
}
