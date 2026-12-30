package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.beans.factory.support.StaticListableBeanFactory;

/**
 * Die Antwort von Claude kommt Teil für Teil an, nicht erst am Ende: Der nachgebaute Anbieter schickt das zweite
 * Teilstück erst, wenn das erste beim Aufrufer war. Sammelte das SDK oder Spring AI die Antwort, liefe der Test ab.
 */
class AnthropicStreamingTest {

    @Test
    @Timeout(30)
    void passesEachDeltaOnBeforeTheNextOneIsSent() throws Exception {
        CountDownLatch firstSeen = new CountDownLatch(1);
        boolean[] inTime = { false };
        HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        server.createContext("/", exchange -> {
            exchange.getRequestBody().readAllBytes();
            exchange.getResponseHeaders().add("Content-Type", "text/event-stream");
            exchange.sendResponseHeaders(200, 0);
            try (OutputStream out = exchange.getResponseBody()) {
                event(out, "message_start", """
                    {"type":"message_start","message":{"id":"msg_1","type":"message","role":"assistant","model":"claude-opus-5-5","content":[],"stop_reason":null,"stop_sequence":null,"usage":{"input_tokens":5,"output_tokens":1}}}""");
                event(out, "content_block_start", """
                    {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}""");
                event(out, "content_block_delta", delta("Trainiere heute "));
                inTime[0] = firstSeen.await(10, TimeUnit.SECONDS);
                event(out, "content_block_delta", delta("den Rücken."));
                event(out, "content_block_stop", "{\"type\":\"content_block_stop\",\"index\":0}");
                event(out, "message_delta", """
                    {"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},"usage":{"output_tokens":9}}""");
                event(out, "message_stop", "{\"type\":\"message_stop\"}");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        server.start();
        try {
            String url = "http://127.0.0.1:" + server.getAddress().getPort();
            AiProperties properties = new AiProperties(List.of("anthropic"), Map.of("anthropic", Map.of("global", url)), null, null, 0, null, null, 5, Duration.ofSeconds(30), null, null);
            AnthropicProviderFactory factory = new AnthropicProviderFactory(
                properties,
                new AnthropicProperties("medium", "low", List.of(), 16000, 8000, true),
                new StaticListableBeanFactory().getBeanProvider(io.micrometer.observation.ObservationRegistry.class)
            );
            AiModelConfig config = new AiModelConfig(
                UUID.randomUUID(),
                AiPurpose.CHAT,
                new AiModelConfig.Settings("anthropic", "claude-opus-5-5", null, "global", 32_000, BigDecimal.ZERO, 8, 10, 1, false)
            );
            StringBuilder text = new StringBuilder();
            // Wie in AgentLoop: ohne Werkzeug-Advisor, Teil für Teil gelesen
            try (
                Stream<ChatResponse> chunks = ChatClient.create(factory.create(config, "test-key"))
                    .prompt()
                    .user("Was heute?")
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .stream()
                    .chatResponse()
                    .toStream(1)
            ) {
                chunks.forEach(chunk -> {
                    String part = chunk.getResult() == null ? null : chunk.getResult().getOutput().getText();
                    if (part != null && !part.isEmpty()) {
                        text.append(part);
                        firstSeen.countDown();
                    }
                });
            }
            assertThat(text).hasToString("Trainiere heute den Rücken.");
            assertThat(inTime[0]).as("erstes Teilstück kam vor dem zweiten an").isTrue();
        } finally {
            server.stop(0);
        }
    }

    private static String delta(String text) {
        return "{\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"text_delta\",\"text\":\"" + text + "\"}}";
    }

    private static void event(OutputStream out, String type, String data) throws IOException {
        out.write(("event: " + type + "\ndata: " + data.strip() + "\n\n").getBytes(StandardCharsets.UTF_8));
        out.flush();
    }
}
