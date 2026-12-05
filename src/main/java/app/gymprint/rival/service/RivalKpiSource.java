package app.gymprint.rival.service;

import app.gymprint.admin.service.KpiSource;
import app.gymprint.repository.DailyCounterStore;
import app.gymprint.rival.repository.RivalAdminStore;
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Kontrahenten auf der Kennzahlenseite (#121, FA-ADM-05, docs/07 12.5): Personen mit eingeschaltetem Modus,
 * bestehende Verbindungen, Höchstzahl je Person, dazu neue Verbindungen, Mitteilungen und Reaktionen je Tag
 * ({@link RivalCounters}). Nur Summen, keine Person.
 */
@Component
class RivalKpiSource implements KpiSource {

    static final String KEY = "rivals";

    private final RivalAdminStore store;
    private final DailyCounterStore counters;
    private final RivalAccessPolicy access;
    private final RivalSettingsService settings;
    private final Clock clock;

    RivalKpiSource(RivalAdminStore store, DailyCounterStore counters, RivalAccessPolicy access, RivalSettingsService settings, Clock clock) {
        this.store = store;
        this.counters = counters;
        this.access = access;
        this.settings = settings;
        this.clock = clock;
    }

    @Override
    public int order() {
        return 40;
    }

    @Override
    public Section section(LocalDate from, LocalDate to) {
        Map<String, Map<LocalDate, Long>> series = counters.series(List.of(RivalCounters.CONNECTIONS, RivalCounters.EVENTS, RivalCounters.REACTIONS), from, to);
        return new Section(
            KEY,
            List.of(
                new Tile("active_persons", (double) store.activePersons(access.consentVersion(), clock.instant()), Unit.COUNT),
                new Tile("connections", (double) store.connections(), Unit.COUNT),
                new Tile("events_30d", (double) sum(series.get(RivalCounters.EVENTS)), Unit.COUNT),
                new Tile("reactions_30d", (double) sum(series.get(RivalCounters.REACTIONS)), Unit.COUNT),
                new Tile("max_rivals", (double) settings.maxRivals(), Unit.COUNT)
            ),
            List.of(
                daily("connections_daily", series.get(RivalCounters.CONNECTIONS), from, to),
                daily("events_daily", series.get(RivalCounters.EVENTS), from, to),
                daily("reactions_daily", series.get(RivalCounters.REACTIONS), from, to)
            )
        );
    }

    private static Series daily(String key, Map<LocalDate, Long> values, LocalDate from, LocalDate to) {
        return Series.daily(key, Unit.COUNT, from, to, day -> (double) values.getOrDefault(day, 0L));
    }

    private static long sum(Map<LocalDate, Long> values) {
        return values.values().stream().mapToLong(Long::longValue).sum();
    }
}
