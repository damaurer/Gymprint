package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import tools.jackson.databind.json.JsonMapper;

/** Bausteine der Agentenschleife (#99). */
class AgentLoopTest {

    private final AgentLoop loop = new AgentLoop(
        null,
        null,
        new AgentRunProperties(Duration.ofSeconds(120), Duration.ofMillis(500), Duration.ofSeconds(15), Duration.ofMinutes(5), 20, Duration.ofDays(90), 2, 2048),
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

    private static final AssistantMessage.ToolCall CALL = new AssistantMessage.ToolCall("1", "function", "get_workout_history", "{}");

    @Test
    void thinkingBlocksKeepTheirPlaceBetweenTheTexts() {
        // spring-ai-anthropic sendet je Nachricht Text, Denkblöcke, Aufrufe: die Nachrichten ergeben hintereinander gelesen
        // die Reihenfolge der Antwort
        assertThat(shape("Ich schaue nach.", List.of("t1"), List.of(0))).containsExactly("|t1|", "Ich schaue nach.||call");
        assertThat(shape("Ich schaue nach.", List.of("t1"), List.of(16))).containsExactly("Ich schaue nach.|t1|call");
        assertThat(shape("Erst. Dann.", List.of("t1", "t2"), List.of(0, 6))).containsExactly("|t1|", "Erst. |t2|", "Dann.||call");
        assertThat(shape("Erst.", List.of("t1", "t2"), List.of(0, 5))).containsExactly("|t1|", "Erst.|t2|call");
        assertThat(shape("", List.of("t1", "t2"), List.of(0, 0))).containsExactly("|t1,t2|call");
        assertThat(shape("\n", List.of("t1"), List.of(0))).containsExactly("|t1|call");
        assertThat(shape("Ohne Denken.", null, List.of())).containsExactly("Ohne Denken.||call");
        assertThat(shape("Unbekannte Lage.", List.of("t1"), List.of())).containsExactly("|t1|", "Unbekannte Lage.||call");
    }

    private static List<String> shape(String text, List<String> thinking, List<Integer> offsets) {
        return AgentLoop.assistantTurn(text, thinking, offsets, CALL)
            .stream()
            .map(AssistantMessage.class::cast)
            .map(message -> {
                List<?> blocks = (List<?>) message.getMetadata().getOrDefault(AgentLoop.PROVIDER_STATE, List.of());
                return message.getText() + "|" + String.join(",", blocks.stream().map(String::valueOf).toList()) + "|" + (message.hasToolCalls() ? "call" : "");
            })
            .toList();
    }

    @Test
    void withoutThinkingNoEmptyMessageRemains() {
        List<Message> messages = new ArrayList<>(List.of(new UserMessage("Hallo")));
        messages.addAll(AgentLoop.assistantTurn("Ich schaue nach.", List.of("t1"), List.of(0), CALL));

        List<Message> without = AgentLoop.withoutProviderState(messages);

        assertThat(without).hasSize(2).noneMatch(message -> message.getMetadata().containsKey(AgentLoop.PROVIDER_STATE));
        assertThat(without.getLast().getText()).isEqualTo("Ich schaue nach.");
        assertThat(((AssistantMessage) without.getLast()).getToolCalls()).containsExactly(CALL);
    }
}
