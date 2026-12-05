package app.gymprint.rival.service;

import app.gymprint.repository.DailyCounterStore;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.springframework.stereotype.Component;

/**
 * Tageszähler des Kontrahenten-Modus für die Kennzahlenseite (#121, {@link RivalKpiSource}): neue Verbindungen,
 * veröffentlichte Mitteilungen und gesendete Reaktionen je Tag (UTC), nur Summen ohne Person. Gezählt wird in der
 * Transaktion des Ereignisses, damit ein Rückrollen nichts zählt.
 */
@Component
class RivalCounters {

    static final String CONNECTIONS = "rival.connections";
    static final String EVENTS = "rival.events";
    static final String REACTIONS = RivalReactionService.REACTIONS_COUNTER;

    private final DailyCounterStore counters;

    RivalCounters(DailyCounterStore counters) {
        this.counters = counters;
    }

    void count(String name, Instant at) {
        counters.increment(LocalDate.ofInstant(at, ZoneOffset.UTC), name);
    }
}
