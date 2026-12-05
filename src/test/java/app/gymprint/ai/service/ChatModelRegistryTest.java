package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Clock;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.beans.factory.support.StaticListableBeanFactory;
import org.springframework.core.env.StandardEnvironment;
import tools.jackson.databind.json.JsonMapper;

/** Beratungskette (#96): {@link AiRequestAdvisor} (Anonymisierung ab #97) muss innerhalb der Werkzeugschleife sitzen. */
class ChatModelRegistryTest {

    @Test
    void requestAdvisorsMustRunAfterTheResilienceAdvisor() {
        assertThatThrownBy(() -> registry(advisor(AiResilienceAdvisor.ORDER)))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("test-advisor");
        assertThatCode(() -> registry(advisor(AiResilienceAdvisor.ORDER + 1))).doesNotThrowAnyException();
    }

    @Test
    void withoutTheAnonymizationNoClientIsBuilt() {
        app.gymprint.ai.domain.AiModelConfig config = new app.gymprint.ai.domain.AiModelConfig(
            java.util.UUID.randomUUID(),
            app.gymprint.ai.domain.AiPurpose.CHAT,
            new app.gymprint.ai.domain.AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, java.math.BigDecimal.ZERO, 8, 10, 1, false)
        );
        assertThatThrownBy(() -> registry(advisor(AiResilienceAdvisor.ORDER + 1)).active(config))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> org.assertj.core.api.Assertions.assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.NOT_ANONYMIZED));
    }

    private static ChatModelRegistry registry(AiRequestAdvisor advisor) {
        AiProperties properties = new AiProperties(List.of("replay"), null, null, null, 0, null, null, 3, java.time.Duration.ofSeconds(30), null, null);
        StaticListableBeanFactory beans = new StaticListableBeanFactory();
        return new ChatModelRegistry(
            List.of(new ReplayProviderFactory(properties, JsonMapper.builder().build())),
            properties,
            new AiSecrets(new StandardEnvironment()),
            new AiUsage(beans.getBeanProvider(io.micrometer.core.instrument.MeterRegistry.class), Clock.systemUTC(), AiCostProperties.none()),
            null,
            Clock.systemUTC(),
            JsonMapper.builder().build(),
            beans.getBeanProvider(io.micrometer.observation.ObservationRegistry.class),
            List.of(advisor)
        );
    }

    private static AiRequestAdvisor advisor(int order) {
        return new AiRequestAdvisor() {
            @Override
            public ChatClientResponse adviseCall(ChatClientRequest request, CallAdvisorChain chain) {
                return chain.nextCall(request);
            }

            @Override
            public reactor.core.publisher.Flux<ChatClientResponse> adviseStream(ChatClientRequest request, org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain chain) {
                return chain.nextStream(request);
            }

            @Override
            public String getName() {
                return "test-advisor";
            }

            @Override
            public int getOrder() {
                return order;
            }
        };
    }
}
