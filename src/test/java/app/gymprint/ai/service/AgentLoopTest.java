package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import tools.jackson.databind.json.JsonMapper;

/** Bausteine der Agentenschleife (#99), Vorlage LOCALlift {@code src/tests/agent.test.ts}. */
class AgentLoopTest {

    private final AgentLoop loop = new AgentLoop(
        null,
        null,
        new AgentRunProperties(Duration.ofSeconds(120), Duration.ofMillis(500), Duration.ofSeconds(15), Duration.ofMinutes(5), 20, Duration.ofDays(90), "-", 2, 2048),
        null,
        JsonMapper.builder().build(),
        null,
        null
    );

    @Test
    void aSignatureIgnoresTheOrderOfKeys() {
        assertThat(loop.signature("add_exercise_to_plan", "{\"planId\":\"P1\",\"name\":\"Dips\"}")).isEqualTo(loop.signature("add_exercise_to_plan", "{\"name\":\"Dips\",\"planId\":\"P1\"}"));
        assertThat(loop.signature("get_statistics", "{\"period\":\"3m\"}")).isNotEqualTo(loop.signature("get_statistics", "{\"period\":\"6m\"}"));
        assertThat(loop.signature("get_existing_plans", "")).isEqualTo(loop.signature("get_existing_plans", "{}"));
        assertThat(loop.signature("get_existing_plans", "{kaputt")).isEqualTo("get_existing_plans:{kaputt");
    }

    @Test
    void aResultIsSuccessfulUnlessItIsAnErrorObject() {
        assertThat(AgentLoop.success("{\"plans\":[]}")).isTrue();
        assertThat(AgentLoop.success("[1,2]")).isTrue();
        assertThat(AgentLoop.success("kein JSON")).isTrue();
        assertThat(AgentLoop.success("{\"error\":\"unknown_reference\"}")).isFalse();
    }

    @Test
    void theBudgetKeepsRoomForTheAnswerButAtLeastHalfTheWindow() {
        assertThat(loop.budget(32_000)).isEqualTo(29_952);
        assertThat(loop.budget(3_000)).isEqualTo(1_500);
    }

    @Test
    void theEstimateCountsTextToolCallsAndToolResults() {
        assertThat(AgentLoop.tokens(null)).isZero();
        assertThat(AgentLoop.tokens("abcd")).isEqualTo(1);
        assertThat(AgentLoop.tokens("abcde")).isEqualTo(2);
        AssistantMessage call = AssistantMessage.builder()
            .content("")
            .toolCalls(List.of(new AssistantMessage.ToolCall("1", "function", "get_statistics", "{\"period\":\"3m\"}")))
            .build();
        ToolResponseMessage result = ToolResponseMessage.builder().responses(List.of(new ToolResponseMessage.ToolResponse("1", "get_statistics", "x".repeat(400)))).build();
        assertThat(AgentLoop.estimate(List.of(new UserMessage("x".repeat(40)), call, result))).isEqualTo(10 + 4 + 4 + 100);
    }
}
