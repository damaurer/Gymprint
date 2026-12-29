package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.config.WireMockTestcontainer;
import app.gymprint.test.AbstractRepositoryIT;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.beans.factory.annotation.Autowired;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Claude als Anbieter (#252, ADR 0108) gegen den WireMock aus {@link WireMockTestcontainer}: Form der Anfrage an
 * {@code /v1/messages} (Schlüssel nur als {@code x-api-key}, keine Temperatur, adaptives Denken mit Denktiefe, Mindestgrenze
 * der Ausgabe, Cache-Markierung), Sprachbefehle auf Haiku ohne Denken, Schema der strukturierten Ausgabe, Strom mit
 * Denkblöcken für die Agentenschleife und Fehler des Anbieters.
 */
class AnthropicProviderIT extends AbstractRepositoryIT {

    static final String MESSAGES = "/v1/messages";
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final HttpClient HTTP = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();
    private static final List<String> MAPPINGS = new ArrayList<>();

    @Autowired
    private AiGateway gateway;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AiConnectionTest connectionTest;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    void stubProvider() throws Exception {
        if (!MAPPINGS.isEmpty()) {
            return;
        }
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"claude-form-", 200, message("Hallo vom Trainer", "end_turn"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"claude-voice-", 200, message("{\"intent\":\"none\"}", "end_turn"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"claude-schema-", 200, message("{\"exercise\":\"Kniebeuge\",\"sets\":3}", "end_turn"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"claude-denied-", 401, Map.of("type", "error", "error", Map.of("type", "authentication_error", "message", "invalid x-api-key")))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"claude-overloaded-", 529, Map.of("type", "error", "error", Map.of("type", "overloaded_error", "message", "Overloaded")))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(streamMapping("\"claude-stream-")));
    }

    @AfterAll
    static void removeStubs() throws Exception {
        for (String id : MAPPINGS) {
            WireMockTestcontainer.removeMapping(id);
        }
        MAPPINGS.clear();
    }

    @BeforeEach
    void allOff() throws Exception {
        stubProvider();
        AiTestSupport.reset(tx, configs, platform);
    }

    @Test
    void theCoachSendsOnlyTheApiKeyAndNoSamplingParameters() throws Exception {
        String model = "claude-form-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));

        String answer;
        try (AiGateway.Client client = gateway.client(newOwner(), AiTask.CHAT)) {
            answer = client.prompt().system("Du bist der Trainer.").user("Hallo").options(ChatOptions.builder().maxTokens(160).temperature(0.0)).call().content();
        }

        assertThat(answer).isEqualTo("Hallo vom Trainer");
        JsonNode request = only(model);
        JsonNode body = JSON.readTree(request.path("body").asString());
        assertThat(body.path("model").asString()).isEqualTo(model);
        assertThat(body.has("temperature")).as("Opus 5.5 lehnt Temperatur ab").isFalse();
        assertThat(body.has("top_p")).isFalse();
        assertThat(body.has("top_k")).isFalse();
        assertThat(body.path("thinking").path("type").asString()).isEqualTo("adaptive");
        assertThat(body.path("output_config").path("effort").asString()).isEqualTo("medium");
        assertThat(body.path("max_tokens").asInt()).as("Mindestgrenze mit Denken").isEqualTo(8000);
        assertThat(body.has("inference_geo")).isFalse();
        assertThat(body.toString()).as("Systemprompt mit Cache-Markierung").contains("cache_control");
        JsonNode headers = request.path("headers");
        assertThat(header(headers, "x-api-key")).isEqualTo(AiTestSupport.KEY_VALUE);
        assertThat(header(headers, "authorization")).as("kein Abo- oder OAuth-Token").isNull();
    }

    @Test
    void voiceCommandsOnHaikuRunWithoutThinking() throws Exception {
        String model = "claude-voice-" + UUID.randomUUID();
        AiModelConfig config = AiTestSupport.activate(tx, entityManager, configs, AiPurpose.VOICE, AiTestSupport.claude(model));
        AnthropicProperties properties = new AnthropicProperties("medium", "low", List.of(model), 16000, 8000, true);
        AnthropicProviderFactory factory = new AnthropicProviderFactory(aiProperties, properties, observations);

        ChatResponse response = factory
            .create(config, AiTestSupport.KEY_VALUE)
            .call(new org.springframework.ai.chat.prompt.Prompt("drei Sätze", ChatOptions.builder().maxTokens(160).temperature(0.0).build()));

        assertThat(response.getResult().getOutput().getText()).contains("none");
        JsonNode body = JSON.readTree(only(model).path("body").asString());
        assertThat(body.path("thinking").path("type").asString()).isEqualTo("disabled");
        assertThat(body.path("output_config").path("effort").asString()).isEqualTo("low");
        assertThat(body.path("max_tokens").asInt()).as("ohne Denken bleibt die Grenze des Aufrufs").isEqualTo(160);
        assertThat(body.has("temperature")).isFalse();
    }

    @Autowired
    private AiProperties aiProperties;

    @Autowired
    private org.springframework.beans.factory.ObjectProvider<io.micrometer.observation.ObservationRegistry> observations;

    @Test
    void structuredOutputGetsAClaudeCompatibleSchema() throws Exception {
        String model = "claude-schema-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));

        Probe probe;
        try (AiGateway.Client client = gateway.client(newOwner(), AiTask.CHAT)) {
            probe = client.prompt().advisors(AdvisorParams.ENABLE_NATIVE_STRUCTURED_OUTPUT).user("Eine Übung mit drei Sätzen").call().entity(Probe.class);
        }

        assertThat(probe).isEqualTo(new Probe("Kniebeuge", 3));
        JsonNode body = JSON.readTree(only(model).path("body").asString());
        JsonNode schema = body.path("output_config").path("format").path("schema");
        assertThat(schema.path("type").asString()).isEqualTo("object");
        assertThat(schema.path("additionalProperties").asBoolean(true)).isFalse();
        assertThat(body.path("output_config").path("effort").asString()).as("Denktiefe bleibt neben dem Schema").isEqualTo("medium");
    }

    /** Die Geräteerkennung geht mit einer Auswahl hinaus, die {@code null} erlaubt: Claude nimmt sie nur als {@code anyOf}. */
    @Test
    void theEquipmentPhotoSchemaReachesClaudeWithoutANullableChoice() throws Exception {
        String model = "claude-schema-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));

        try (AiGateway.Client client = gateway.client(newOwner(), AiTask.CHAT)) {
            client
                .prompt()
                .user("Welche Geräte?")
                .advisors(advisor ->
                    advisor
                        .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), JSON))
                        .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                        .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), EquipmentPhotoPrompt.format())
                )
                .call()
                .content();
        }

        JsonNode unit = JSON.readTree(only(model).path("body").asString()).at("/output_config/format/schema/properties/devices/items/properties/weightUnit");
        assertThat(unit).isEqualTo(JSON.readTree("{\"anyOf\": [{\"type\": \"string\", \"enum\": [\"kg\", \"lb\"]}, {\"type\": \"null\"}]}"));
    }

    @Test
    void streamedAnswersCarryTheThinkingBlocksForTheAgentLoop() throws Exception {
        String model = "claude-stream-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));

        List<ChatResponse> chunks;
        try (AiGateway.Client client = gateway.client(newOwner(), AiTask.CHAT)) {
            chunks = client.prompt().user("Hallo").stream().chatResponse().collectList().block();
        }

        assertThat(chunks).isNotNull();
        StringBuilder text = new StringBuilder();
        Object state = null;
        for (ChatResponse chunk : chunks) {
            if (chunk.getResult() == null || chunk.getResult().getOutput() == null) {
                continue;
            }
            if (chunk.getResult().getOutput().getText() != null) {
                text.append(chunk.getResult().getOutput().getText());
            }
            Object found = chunk.getResult().getOutput().getMetadata().get(AgentLoop.PROVIDER_STATE);
            state = found == null ? state : found;
        }
        assertThat(text.toString()).isEqualTo("Hallo!");
        assertThat(state).as("Denkblöcke unter dem Schlüssel, den AgentLoop zurückgibt").isInstanceOf(List.class);
        assertThat((List<?>) state).hasSize(1);
    }

    @Test
    void aRejectedKeyIsReportedAsUnauthorized() {
        AiModelConfig config = AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude("claude-denied-" + UUID.randomUUID()));

        List<AiConnectionTest.CheckResult> results = connectionTest.run(config);

        assertThat(results.getFirst().check()).isEqualTo(AiConnectionTest.Check.REACHABLE);
        assertThat(results.getFirst().status()).isEqualTo(AiConnectionTest.Status.FAILED);
        assertThat(results.getFirst().errorKey()).isEqualTo("error.ai.check.unauthorized");
    }

    @Test
    void anOverloadedProviderIsTransientAndRetriedBySdk() throws Exception {
        String model = "claude-overloaded-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.claude(model));

        assertThatThrownBy(() -> {
            try (AiGateway.Client client = gateway.client(newOwner(), AiTask.CHAT)) {
                client.prompt().user("Hallo").call().content();
            }
        })
            .isInstanceOf(TransientAiException.class)
            .hasMessage("AI provider responded 529");
        // Erster Versuch und die Wiederholungen aus gymprint.ai.max-retries (Test: 2)
        assertThat(requestsWith(model)).hasSize(3);
    }

    record Probe(String exercise, int sets) {}

    private static String header(JsonNode headers, String name) {
        for (Map.Entry<String, JsonNode> entry : headers.properties()) {
            if (entry.getKey().equalsIgnoreCase(name)) {
                JsonNode value = entry.getValue();
                return value.isArray() ? value.get(0).asString() : value.asString();
            }
        }
        return null;
    }

    private static JsonNode only(String model) throws IOException, InterruptedException {
        List<JsonNode> requests = requestsWith(model);
        assertThat(requests).hasSize(1);
        return requests.getFirst();
    }

    /** Anfragen an {@code /v1/messages} mit diesem Modell, mit Kopfzeilen (anders als {@code requestBodies}). */
    static List<JsonNode> requestsWith(String model) throws IOException, InterruptedException {
        HttpResponse<String> response = HTTP.send(
            HttpRequest.newBuilder(URI.create(WireMockTestcontainer.url() + "/__admin/requests/find"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString("{\"method\":\"POST\",\"urlPath\":\"" + MESSAGES + "\"}"))
                .build(),
            HttpResponse.BodyHandlers.ofString()
        );
        List<JsonNode> requests = new ArrayList<>();
        JSON.readTree(response.body()).path("requests").forEach(request -> {
            if (request.path("body").asString().contains("\"" + model + "\"")) {
                requests.add(request);
            }
        });
        return requests;
    }

    /** Antwort der Messages-API mit Denkblock und Text. */
    static Map<String, Object> message(String text, String stopReason) {
        return response(List.of(Map.of("type", "thinking", "thinking", "", "signature", "sig-test"), Map.of("type", "text", "text", text)), stopReason);
    }

    static Map<String, Object> response(List<Map<String, Object>> content, String stopReason) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("id", "msg_test");
        body.put("type", "message");
        body.put("role", "assistant");
        body.put("model", "claude-test");
        body.put("content", content);
        body.put("stop_reason", stopReason);
        body.put("stop_sequence", null);
        body.put("usage", Map.of("input_tokens", 5, "output_tokens", 2));
        return body;
    }

    static String mapping(int priority, String bodyContains, int status, Map<String, Object> body) {
        Map<String, Object> mapping = new LinkedHashMap<>();
        mapping.put("priority", priority);
        mapping.put("request", Map.of("method", "POST", "urlPath", MESSAGES, "bodyPatterns", List.of(Map.of("contains", bodyContains))));
        mapping.put("response", Map.of("status", status, "headers", Map.of("Content-Type", "application/json"), "jsonBody", body));
        return JSON.writeValueAsString(mapping);
    }

    /** Ereignisstrom der Messages-API: Denkblock mit Signatur, dann Text. */
    private static String streamMapping(String bodyContains) {
        List<String> events = List.of(
            event("message_start", Map.of("type", "message_start", "message", response(List.of(), null))),
            event("content_block_start", Map.of("type", "content_block_start", "index", 0, "content_block", Map.of("type", "thinking", "thinking", "", "signature", ""))),
            event("content_block_delta", Map.of("type", "content_block_delta", "index", 0, "delta", Map.of("type", "signature_delta", "signature", "sig-stream"))),
            event("content_block_stop", Map.of("type", "content_block_stop", "index", 0)),
            event("content_block_start", Map.of("type", "content_block_start", "index", 1, "content_block", Map.of("type", "text", "text", ""))),
            event("content_block_delta", Map.of("type", "content_block_delta", "index", 1, "delta", Map.of("type", "text_delta", "text", "Hallo!"))),
            event("content_block_stop", Map.of("type", "content_block_stop", "index", 1)),
            event("message_delta", Map.of("type", "message_delta", "delta", Map.of("stop_reason", "end_turn"), "usage", Map.of("output_tokens", 3))),
            event("message_stop", Map.of("type", "message_stop"))
        );
        Map<String, Object> mapping = new LinkedHashMap<>();
        mapping.put("priority", 5);
        mapping.put("request", Map.of("method", "POST", "urlPath", MESSAGES, "bodyPatterns", List.of(Map.of("contains", bodyContains))));
        mapping.put("response", Map.of("status", 200, "headers", Map.of("Content-Type", "text/event-stream"), "body", String.join("", events)));
        return JSON.writeValueAsString(mapping);
    }

    private static String event(String name, Map<String, Object> data) {
        return "event: " + name + "\ndata: " + JSON.writeValueAsString(data) + "\n\n";
    }
}
