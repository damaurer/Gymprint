package app.gymprint.event;

import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Aufbewahrung der Outbox (#64, #125, docs/03 B8): zugestellte Domänenereignisse nach {@code gymprint.events.retention}. */
@Configuration(proxyBeanMethods = false)
class EventRetention {

    @Bean
    RetentionPolicy domainEventsRetention(OutboxStore store, EventProperties properties) {
        return RetentionPolicy.daily("domain-events", properties.retention(), (before, now) ->
            RetentionBatches.repeat(limit -> store.deleteDeliveredBefore(before, limit))
        );
    }
}
