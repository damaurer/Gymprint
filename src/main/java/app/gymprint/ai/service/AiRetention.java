package app.gymprint.ai.service;

import app.gymprint.ai.repository.AgentRunStore;
import app.gymprint.ai.repository.AiUsageStore;
import app.gymprint.repository.DailyCounterStore;
import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Aufbewahrung der KI (#98, #103, #125, TNFA-05, docs/03 B8): Läufe samt Debug-Daten und Werkzeugaufrufe, Tageszähler
 * der Kontingente und die Kennzahlen-Tage ({@code daily_counter}) nach {@code gymprint.ai.runs.retention} (90 Tage).
 * Konversationen bleiben bis „Verlauf leeren“.
 */
@Configuration(proxyBeanMethods = false)
class AiRetention {

    @Bean
    RetentionPolicy aiRunsRetention(AgentRunStore runs, AgentRunProperties properties) {
        return RetentionPolicy.daily(
            "ai-runs",
            properties.retention(),
            (before, now) ->
                RetentionBatches.repeat(limit -> runs.deleteRunsOlderThan(before, limit)) +
                RetentionBatches.repeat(limit -> runs.deleteToolInvocationsOlderThan(before, limit))
        );
    }

    @Bean
    RetentionPolicy aiUsageDaysRetention(AiUsageStore usage, AgentRunProperties properties) {
        return RetentionPolicy.daily("ai-usage-days", properties.retention(), (before, now) ->
            RetentionBatches.repeat(limit -> usage.deleteOlderThan(LocalDate.ofInstant(before, ZoneOffset.UTC), limit))
        );
    }

    /**
     * KI-Kosten je Person (#254): 25 Monate ({@code gymprint.ai.costs-retention}), damit „Verbrauch“ und die
     * Kostenumlage (#255) zwei volle Jahre vergleichen können.
     */
    @Bean
    RetentionPolicy aiUsageCostsRetention(app.gymprint.ai.repository.AiUsageCostStore costs, @org.springframework.beans.factory.annotation.Value("${gymprint.ai.costs-retention:P760D}") java.time.Duration retention) {
        return RetentionPolicy.daily("ai-usage-costs", retention, (before, now) ->
            RetentionBatches.repeat(limit -> costs.deleteOlderThan(LocalDate.ofInstant(before, ZoneOffset.UTC), limit))
        );
    }

    /** Tageszähler der Kennzahlenseite (#103) ohne Personenbezug: dieselbe Frist, gebraucht werden nur 30 Tage. */
    @Bean
    RetentionPolicy dailyCountersRetention(DailyCounterStore counters, AgentRunProperties properties) {
        return RetentionPolicy.daily("daily-counters", properties.retention(), (before, now) ->
            RetentionBatches.repeat(limit -> counters.deleteOlderThan(LocalDate.ofInstant(before, ZoneOffset.UTC), limit))
        );
    }
}
