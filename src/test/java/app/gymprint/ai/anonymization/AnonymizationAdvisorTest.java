package app.gymprint.ai.anonymization;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.service.AiUnavailableException;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.DefaultToolDefinition;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.beans.factory.support.StaticListableBeanFactory;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Flux;

/** Advisor und Werkzeuge der Anonymisierung (#97) ohne Spring-Kontext. */
class AnonymizationAdvisorTest {

    private final SimpleMeterRegistry meters = new SimpleMeterRegistry();
    private final AnonymizationAdvisor advisor = advisor(meters);

    private static AnonymizationAdvisor advisor(MeterRegistry meters) {
        StaticListableBeanFactory beans = new StaticListableBeanFactory();
        beans.addBean("meters", meters);
        return new AnonymizationAdvisor(beans.getBeanProvider(MeterRegistry.class));
    }

    /** Kette, die nur festhält, was beim Modell ankäme. */
    private static final class Capture implements CallAdvisorChain {

        final AtomicReference<Prompt> sent = new AtomicReference<>();

        @Override
        public ChatClientResponse nextCall(ChatClientRequest request) {
            sent.set(request.prompt());
            return ChatClientResponse.builder().chatResponse(new ChatResponse(List.of(new Generation(new AssistantMessage("ok"))))).context(request.context()).build();
        }

        @Override
        public List<CallAdvisor> getCallAdvisors() {
            return List.of();
        }

        @Override
        public CallAdvisorChain copy(CallAdvisor after) {
            return this;
        }
    }

    @Test
    void everyMessageOfTheHistoryIsAnonymized() {
        AiRun run = AiRunTest.ANONYMIZER.forSubject(AiCanary.subject(), AiTask.PLAN_GENERATION);
        String plan = run.ref(ReferenceKind.PLAN, AiCanary.PLAN_ID);
        List<Message> history = List.of(
            SystemMessage.builder().text("Person: " + AiCanary.NAME + ", Gym " + AiCanary.GYM).build(),
            UserMessage.builder().text(AiCanary.prompt(run)).build(),
            AssistantMessage.builder().content("").toolCalls(List.of(new AssistantMessage.ToolCall("1", "function", "lookup", "{\"plan\":\"" + plan + "\",\"mail\":\"" + AiCanary.EMAIL + "\"}"))).build(),
            ToolResponseMessage.builder().responses(List.of(new ToolResponseMessage.ToolResponse("1", "lookup", "{\"id\":\"" + AiCanary.PLAN_ID + "\",\"owner\":\"" + AiCanary.ACCOUNT_ID + "\",\"gym\":\"" + AiCanary.GYM + "\",\"date\":\"" + run.today() + "\"}"))).build()
        );
        Capture chain = new Capture();

        advisor.adviseCall(new ChatClientRequest(new Prompt(history), Map.of(AiRun.CONTEXT_KEY, run)), chain);

        List<String> texts = new ArrayList<>();
        chain.sent.get().getInstructions().forEach(message -> texts.add(AnonymizationAdvisor.text(message)));
        assertThat(AiCanary.leaks(texts, run.today())).isEmpty();
        assertThat(String.join("\n", texts)).contains("\"plan\":\"P1\"").contains("\"id\":\"P1\"").contains("\"owner\":\"[ID]\"").contains("\"date\":\"heute\"");
        assertThat(run.sent()).hasSize(1);
        assertThat(meters.counter("gymprint.ai.anonymization.masked", "task", "plan_generation", "kind", "email").count()).isEqualTo(2);
    }

    /** {@code ChatClient.stream()} kennt nur Stream-Advisor: dort muss dieselbe Anonymisierung greifen. */
    @Test
    void streamingRequestsAreAnonymizedToo() {
        AiRun run = AiRunTest.ANONYMIZER.forSubject(AiCanary.subject(), AiTask.CHAT);
        AtomicReference<Prompt> sent = new AtomicReference<>();
        StreamAdvisorChain chain = new StreamAdvisorChain() {
            @Override
            public Flux<ChatClientResponse> nextStream(ChatClientRequest request) {
                sent.set(request.prompt());
                return Flux.just(ChatClientResponse.builder().chatResponse(new ChatResponse(List.of(new Generation(new AssistantMessage("ok"))))).build());
            }

            @Override
            public List<StreamAdvisor> getStreamAdvisors() {
                return List.of();
            }

            @Override
            public StreamAdvisorChain copy(StreamAdvisor after) {
                return this;
            }
        };

        advisor.adviseStream(new ChatClientRequest(new Prompt(AiCanary.prompt(run)), Map.of(AiRun.CONTEXT_KEY, run)), chain).blockLast();

        assertThat(AiCanary.leaks(List.of(AnonymizationAdvisor.text(sent.get().getInstructions().getFirst())), run.today())).isEmpty();
        assertThat(run.sent()).hasSize(1);

        Flux<ChatClientResponse> withoutRun = advisor.adviseStream(new ChatClientRequest(new Prompt("Hallo"), Map.of()), chain);
        sent.set(null);
        assertThatThrownBy(withoutRun::blockLast).isInstanceOf(AiUnavailableException.class);
        assertThat(sent.get()).isNull();
    }

    @Test
    void withoutRunAudioOrRivalTextsNothingIsSent() {
        Capture chain = new Capture();
        ChatClientRequest withoutRun = new ChatClientRequest(new Prompt("Hallo"), Map.of());
        assertThatThrownBy(() -> advisor.adviseCall(withoutRun, chain))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.NOT_ANONYMIZED));

        AiRun run = AiRunTest.ANONYMIZER.forSubject(AiSubject.builder(UUID.randomUUID()).exclude("Heute gewinnst du").build(), AiTask.VOICE_COMMAND);
        UserMessage audio = UserMessage.builder().text("Satz fertig").media(new Media(MimeTypeUtils.parseMimeType("audio/wav"), new org.springframework.core.io.ByteArrayResource(new byte[] { 1 }))).build();
        assertThatThrownBy(() -> advisor.adviseCall(new ChatClientRequest(new Prompt(audio), Map.of(AiRun.CONTEXT_KEY, run)), chain)).isInstanceOf(AiUnavailableException.class);
        assertThatThrownBy(() -> advisor.adviseCall(new ChatClientRequest(new Prompt("Kontrahent: Heute gewinnst du!"), Map.of(AiRun.CONTEXT_KEY, run)), chain)).isInstanceOf(ExcludedContentException.class);

        assertThat(chain.sent.get()).isNull();
    }

    @Test
    void toolArgumentsAreRestoredAndUnknownPlaceholdersNeverReachTheTool() {
        AiRun run = AiRunTest.ANONYMIZER.forSubject(AiCanary.subject(), AiTask.CHAT);
        run.ref(ReferenceKind.PLAN, AiCanary.PLAN_ID);
        List<String> received = new ArrayList<>();
        ToolCallback tool = new ToolCallback() {
            @Override
            public ToolDefinition getToolDefinition() {
                return DefaultToolDefinition.builder().name("plan").description("Plan").inputSchema("{}").build();
            }

            @Override
            public String call(String toolInput) {
                received.add(toolInput);
                return "{}";
            }

            @Override
            public String call(String toolInput, ToolContext context) {
                return call(toolInput);
            }
        };
        ToolCallback wrapped = AiRunTest.ANONYMIZER.tools(run, tool).getFirst();

        wrapped.call("{\"plan\":\"P1\",\"sets\":3,\"note\":\"Rudern\"}");
        assertThat(received).containsExactly("{\"plan\":\"" + AiCanary.PLAN_ID + "\",\"sets\":3,\"note\":\"Rudern\"}");

        assertThat(wrapped.call("{\"plan\":\"P2\"}")).contains("unknown_reference");
        assertThat(wrapped.call("{\"plan\":\"" + UUID.randomUUID() + "\"}")).contains("unknown_reference");
        assertThat(wrapped.call("{\"plans\":[\"U4\"]}")).contains("unknown_reference");
        assertThat(wrapped.call("kein JSON")).contains("invalid_arguments");
        assertThat(received).hasSize(1);
    }
}
