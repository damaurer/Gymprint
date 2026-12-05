package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.service.AiCostProperties.ModelPrice;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.support.StaticListableBeanFactory;

/** Kosten und Budget der Modellaufrufe für die Überwachung (#124, docs/03 B6 „LLM-Anbieter“). */
class AiUsageCostTest {

    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();

    private AiUsage usage(AiCostProperties costs) {
        StaticListableBeanFactory beans = new StaticListableBeanFactory();
        beans.addBean("registry", registry);
        return new AiUsage(beans.getBeanProvider(MeterRegistry.class), Clock.systemUTC(), costs);
    }

    private static AiCostProperties costs(BigDecimal budget) {
        return new AiCostProperties("USD", budget, List.of(new ModelPrice("mistral-small-latest", null, new BigDecimal("0.10"), null, null, new BigDecimal("0.30"))));
    }

    @Test
    void countsTokensTimesPricePerPurposeAndModel() {
        AiUsage usage = usage(costs(new BigDecimal("50")));

        usage.record(AiPurpose.CHAT, "mistral-small-latest", AiUsage.Outcome.SUCCESS, Duration.ofMillis(300), 2_000_000, 1_000_000);
        usage.record(AiPurpose.CHAT, "mistral-small-latest", AiUsage.Outcome.SUCCESS, Duration.ofMillis(300), 1_000_000, 0);

        double cost = registry.get("gymprint.ai.cost").tag("purpose", "chat").tag("model", "mistral-small-latest").counter().count();
        assertThat(cost).isCloseTo(0.2 + 0.3 + 0.1, within(1e-9));
        assertThat(registry.get("gymprint.ai.budget.monthly").gauge().value()).isEqualTo(50);
    }

    @Test
    void modelWithoutPriceCountsUnpricedTokens() {
        AiUsage usage = usage(costs(null));

        usage.record(AiPurpose.CHAT, "neues-modell", AiUsage.Outcome.SUCCESS, Duration.ofMillis(300), 100, 50);

        assertThat(registry.find("gymprint.ai.cost").counter()).isNull();
        assertThat(registry.get("gymprint.ai.tokens.unpriced").tag("model", "neues-modell").counter().count()).isEqualTo(150);
        assertThat(registry.find("gymprint.ai.budget.monthly").gauge()).as("ohne Budget kein Messwert").isNull();
    }

    @Test
    void callsWithoutModelOrTokensCostNothing() {
        AiUsage usage = usage(costs(null));

        usage.record(AiPurpose.CHAT, AiUsage.Outcome.FAILURE, Duration.ofMillis(300), 100, 0);
        usage.record(AiPurpose.CHAT, "mistral-small-latest", AiUsage.Outcome.REJECTED, Duration.ZERO, 0, 0);

        assertThat(registry.find("gymprint.ai.cost").counter()).isNull();
        assertThat(registry.find("gymprint.ai.tokens.unpriced").counter()).isNull();
    }
}
