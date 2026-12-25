package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.config.WireMockTestcontainer;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Agentenschleife mit Claude gegen WireMock, vom Lauf bis zur zweiten Anfrage: „Passe den Plan anhand meines letzten
 * Trainings an“ endete nach „Trainingsverlauf gelesen“ mit einem Fehler, weil der Satz vor dem Werkzeugaufruf vor statt
 * nach dem Denkblock zurückging. Claude bindet Denkblöcke an den Verlauf davor und lehnt das mit 400 ab.
 */
class AnthropicAgentLoopIT extends AbstractRepositoryIT {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final String INTRO = "Ich schaue mir zuerst dein letztes Training an.";
    private static final String ANSWER = "Du hast noch keine Einheit abgeschlossen.";

    @Autowired
    private AgentRunService service;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AgentRunRepository runs;

    @Autowired
    private ChatMessageRepository messages;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    private final List<String> mappings = new ArrayList<>();

    @BeforeEach
    void allOff() {
        AiTestSupport.reset(tx, configs, platform);
    }

    @AfterEach
    void removeStubs() throws Exception {
        for (String id : mappings) {
            WireMockTestcontainer.removeMapping(id);
        }
    }

    @Test
    void theThinkingBlockGoesBackBeforeTheSentenceThatFollowedIt() throws Exception {
        String model = "claude-loop-order-" + UUID.randomUUID();
        stubFirstAnswer(model);
        stub(5, model, List.of(contains("\"tool_result\"")), 200, stream(text(0, ANSWER), "end_turn"));

        AgentRun run = run(model);

        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.DONE);
        List<JsonNode> sent = AnthropicProviderIT.requestsWith(model);
        assertThat(sent).hasSize(2);
        List<String> blocks = new ArrayList<>();
        JsonNode second = body(sent, "\"tool_result\"");
        // Aufeinanderfolgende Nachrichten des Assistenten fasst die Messages-API zu einer zusammen
        second.path("messages").forEach(message -> {
            if (!"assistant".equals(message.path("role").asString())) {
                return;
            }
            JsonNode content = message.path("content");
            if (content.isString()) {
                blocks.add("text");
            } else {
                content.forEach(block -> blocks.add(block.path("type").asString()));
            }
        });
        assertThat(blocks).containsExactly("thinking", "text", "tool_use");
        assertThat(second.path("tool_choice").path("disable_parallel_tool_use").asBoolean()).as("die Schleife führt einen Aufruf je Antwort aus").isTrue();
    }

    @Test
    void rejectedThinkingBlocksAreDroppedOnceInsteadOfFailingTheRun() throws Exception {
        String model = "claude-loop-reject-" + UUID.randomUUID();
        stubFirstAnswer(model);
        Map<String, Object> error = Map.of("type", "error", "error", Map.of("type", "invalid_request_error", "message", "Invalid `signature` in `thinking` block."));
        stub(4, model, List.of(contains("\"tool_result\""), contains("sig-loop")), 400, JSON.writeValueAsString(error));
        stub(5, model, List.of(contains("\"tool_result\"")), 200, stream(text(0, ANSWER), "end_turn"));

        AgentRun run = run(model);

        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.DONE);
        assertThat(run.getIterations()).isEqualTo(2);
        assertThat(AnthropicProviderIT.requestsWith(model)).hasSize(3);
    }

    @Test
    void anotherRejectionStillEndsTheRunWithAnError() throws Exception {
        String model = "claude-loop-denied-" + UUID.randomUUID();
        stubFirstAnswer(model);
        Map<String, Object> error = Map.of("type", "error", "error", Map.of("type", "invalid_request_error", "message", "nope"));
        stub(4, model, List.of(contains("\"tool_result\"")), 400, JSON.writeValueAsString(error));

        AgentRun run = send(model);

        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.ERROR);
        assertThat(run.getErrorKey()).isEqualTo("provider_error");
        assertThat(AnthropicProviderIT.requestsWith(model)).as("genau ein zweiter Versuch").hasSize(3);
    }

    private AgentRun run(String model) {
        AgentRun run = send(model);
        String content = tx.execute(status -> messages.findByIdAndOwnerId(run.getMessageId(), run.getOwnerId()).orElseThrow().getContent());
        assertThat(content).isEqualTo(INTRO + "\n\n" + ANSWER);
        return run;
    }

    private AgentRun send(String model) {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));
        TestUser user = newUser();
        AgentRunService.StartedRun started = service.send(user.ownerId(), UUID.randomUUID(), "Passe den Plan anhand meines letzten Trainings an", false);
        AgentLoopIT.Collector client = new AgentLoopIT.Collector();
        service.subscribe(user.ownerId(), started.runId(), client, null);
        await().atMost(Duration.ofSeconds(15)).until(client::completed);
        return tx.execute(status -> runs.requireOwned(started.runId(), user.ownerId()));
    }

    private static JsonNode body(List<JsonNode> requests, String containing) {
        return requests.stream().map(request -> request.path("body").asString()).filter(body -> body.contains(containing)).map(JSON::readTree).findFirst().orElseThrow();
    }

    /** Erste Antwort wie beim gemeldeten Fehler: Denkblock, ein Satz, dann der Werkzeugaufruf. */
    private void stubFirstAnswer(String model) throws Exception {
        List<String> events = new ArrayList<>();
        events.add(event("content_block_start", Map.of("index", 0, "content_block", Map.of("type", "thinking", "thinking", "", "signature", ""))));
        events.add(event("content_block_delta", Map.of("index", 0, "delta", Map.of("type", "signature_delta", "signature", "sig-loop"))));
        events.add(event("content_block_stop", Map.of("index", 0)));
        events.addAll(text(1, INTRO));
        events.add(event("content_block_start", Map.of("index", 2, "content_block", Map.of("type", "tool_use", "id", "toolu_loop", "name", "get_workout_history", "input", Map.of()))));
        events.add(event("content_block_delta", Map.of("index", 2, "delta", Map.of("type", "input_json_delta", "partial_json", "{\"limit\":1}"))));
        events.add(event("content_block_stop", Map.of("index", 2)));
        stub(9, model, List.of(), 200, stream(events, "tool_use"));
    }

    private void stub(int priority, String model, List<Map<String, Object>> patterns, int status, String body) throws Exception {
        List<Map<String, Object>> all = new ArrayList<>(patterns);
        all.add(contains("\"" + model + "\""));
        Map<String, Object> mapping = new LinkedHashMap<>();
        mapping.put("priority", priority);
        mapping.put("request", Map.of("method", "POST", "urlPath", AnthropicProviderIT.MESSAGES, "bodyPatterns", all));
        mapping.put("response", Map.of("status", status, "headers", Map.of("Content-Type", status == 200 ? "text/event-stream" : "application/json"), "body", body));
        mappings.add(WireMockTestcontainer.addMapping(JSON.writeValueAsString(mapping)));
    }

    private static Map<String, Object> contains(String text) {
        return Map.of("contains", text);
    }

    private static List<String> text(int index, String text) {
        return List.of(
            event("content_block_start", Map.of("index", index, "content_block", Map.of("type", "text", "text", ""))),
            event("content_block_delta", Map.of("index", index, "delta", Map.of("type", "text_delta", "text", text))),
            event("content_block_stop", Map.of("index", index))
        );
    }

    private static String stream(List<String> content, String stopReason) {
        return (
            event("message_start", Map.of("message", AnthropicProviderIT.response(List.of(), null))) +
            String.join("", content) +
            event("message_delta", Map.of("delta", Map.of("stop_reason", stopReason), "usage", Map.of("output_tokens", 3))) +
            event("message_stop", Map.of())
        );
    }

    private static String event(String type, Map<String, Object> data) {
        Map<String, Object> event = new LinkedHashMap<>(data);
        event.put("type", type);
        return "event: " + type + "\ndata: " + JSON.writeValueAsString(event) + "\n\n";
    }
}
