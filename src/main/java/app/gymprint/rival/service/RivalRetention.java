package app.gymprint.rival.service;

import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import app.gymprint.retention.RetentionPolicy.Cadence;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalPairingStore;
import app.gymprint.rival.repository.RivalReactionStore;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Aufbewahrung des Kontrahenten-Modus (#116, #119, #122, #125, docs/02 §3.8a, NFA-14, ADR 0095), ausgeführt von
 * {@code RetentionJob}:
 *
 * <ul>
 *   <li>{@code rival-events}: Mitteilungen samt Bestleistungen, Zustellungen und Reaktionen nach 90 Tagen (Kaskade);
 *   <li>{@code rival-delivery-protocol}: Zustellprotokoll (Zustand, Zeitpunkte des Sendens) von Zustellungen und
 *       Reaktionen nach 7 Tagen, die Zeile bleibt als Verlauf ({@code archived});
 *   <li>{@code rival-reaction-sends}: Zeitpunkte gesendeter Reaktionen nach einem Tag (Grenze je Stunde, Erkennung
 *       auffällig vieler Reaktionen);
 *   <li>{@code rival-pairing}: stündlich abgelaufene und verbrauchte Kopplungstoken, Vorgänge nach der Frist, Anzeigen
 *       nach einer Stunde und alte Fehlversuche.
 * </ul>
 *
 * <p>Zusätzlich zur gemeinsamen Metrik bleibt {@code gymprint.rival.retention} mit {@code kind} {@code event},
 * {@code reaction}, {@code protocol} und {@code send} (Dashboard „Kontrahenten“).
 */
@Configuration(proxyBeanMethods = false)
class RivalRetention {

    @Bean
    RetentionPolicy rivalEventsRetention(RivalEventStore events, RivalReactionStore reactions, RivalProperties properties, MeterRegistry meters) {
        return RetentionPolicy.daily("rival-events", properties.events().retention(), (before, now) -> {
            // Reaktionen gehen mit ihren Mitteilungen (Kaskade); gezählt vorher für die Metrik
            int reactionsRemoved = reactions.countOnEventsBefore(before);
            long removed = RetentionBatches.repeat(limit -> events.deleteCreatedBefore(before, limit));
            meters.counter("gymprint.rival.retention", "kind", "event").increment(removed);
            meters.counter("gymprint.rival.retention", "kind", "reaction").increment(reactionsRemoved);
            return removed;
        });
    }

    @Bean
    RetentionPolicy rivalDeliveryProtocolRetention(RivalEventStore events, RivalReactionStore reactions, RivalProperties properties, MeterRegistry meters) {
        return RetentionPolicy.daily("rival-delivery-protocol", properties.events().deliveryRetention(), (before, now) -> {
            long archived =
                RetentionBatches.repeat(limit -> events.archiveDeliveriesBefore(before, limit)) +
                RetentionBatches.repeat(limit -> reactions.archiveBefore(before, limit));
            meters.counter("gymprint.rival.retention", "kind", "protocol").increment(archived);
            return archived;
        });
    }

    @Bean
    RetentionPolicy rivalReactionSendsRetention(RivalReactionStore reactions, MeterRegistry meters) {
        return RetentionPolicy.daily("rival-reaction-sends", RivalReactionService.SEND_RETENTION, (before, now) -> {
            long removed = RetentionBatches.repeat(limit -> reactions.deleteSendsBefore(before, limit));
            meters.counter("gymprint.rival.retention", "kind", "send").increment(removed);
            return removed;
        });
    }

    /** Frist 0: Token gehen gleich nach Ablauf, nur die Anzeigen zählen eine Stunde für die Ratenbegrenzung. */
    @Bean
    RetentionPolicy rivalPairingRetention(RivalPairingStore pairings, RivalProperties properties) {
        return RetentionPolicy.of("rival-pairing", Duration.ZERO, Cadence.HOURLY, (before, now) ->
            pairings.purge(now, now.minus(Duration.ofHours(1)), now.minus(properties.pairing().codeFailureWindow()))
        );
    }
}
