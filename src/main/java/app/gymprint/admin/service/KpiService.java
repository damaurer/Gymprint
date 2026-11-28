package app.gymprint.admin.service;

import app.gymprint.account.service.AccountActivityService;
import app.gymprint.repository.DailyCounterStore;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;

/**
 * Kennzahlen der Administration (#103, FA-ADM-05, docs/03 A13): aktive Konten (7 und 30 Tage, täglich aktive), dazu die
 * Abschnitte der Module ({@link KpiSource}, z. B. KI und Push). Ein eigener Lese-Dienst über Aggregate, fünf Minuten
 * zwischengespeichert; dieselben Kacheln stehen als Micrometer-Messwerte {@code gymprint.kpi} (Tags {@code section},
 * {@code key}) für die Dashboards (#124) bereit. Nur Summen, keine Person.
 */
@Service
public class KpiService {

    /** Zeitraum des Verlaufs in Tagen (heute eingeschlossen). */
    public static final int DAYS = 30;

    static final Duration CACHE = Duration.ofMinutes(5);
    static final String ACCOUNTS = "accounts";

    private static final Logger LOG = LoggerFactory.getLogger(KpiService.class);

    private final AccountActivityService activity;
    private final DailyCounterStore counters;
    private final List<KpiSource> sources;
    private final MeterRegistry meters;
    private final Clock clock;
    private final Set<String> gauges = ConcurrentHashMap.newKeySet();
    private volatile Overview cached;

    KpiService(AccountActivityService activity, DailyCounterStore counters, List<KpiSource> sources, MeterRegistry meters, Clock clock) {
        this.activity = activity;
        this.counters = counters;
        this.sources = sources.stream().sorted(Comparator.comparingInt(KpiSource::order)).toList();
        this.meters = meters;
        this.clock = clock;
    }

    /** Antwort der Kennzahlenseite. */
    public record Overview(Instant computedAt, LocalDate from, LocalDate to, List<KpiSource.Section> sections) {}

    /** Stand der Kennzahlen, höchstens fünf Minuten alt. */
    public Overview overview() {
        Overview current = cached;
        Instant now = clock.instant();
        if (current != null && current.computedAt().plus(CACHE).isAfter(now)) {
            return current;
        }
        synchronized (this) {
            current = cached;
            if (current != null && current.computedAt().plus(CACHE).isAfter(now)) {
                return current;
            }
            current = compute(now);
            cached = current;
        }
        register(current);
        return current;
    }

    private Overview compute(Instant now) {
        LocalDate to = LocalDate.ofInstant(now, ZoneOffset.UTC);
        LocalDate from = to.minusDays(DAYS - 1L);
        List<KpiSource.Section> sections = new ArrayList<>();
        sections.add(accounts(from, to));
        for (KpiSource source : sources) {
            try {
                sections.add(source.section(from, to));
            } catch (RuntimeException e) {
                LOG.warn("Kennzahlen eines Abschnitts nicht berechnet ({})", e.getClass().getSimpleName());
            }
        }
        return new Overview(now, from, to, List.copyOf(sections));
    }

    private KpiSource.Section accounts(LocalDate from, LocalDate to) {
        Map<LocalDate, Long> daily = counters.series(List.of(AccountActivityService.ACTIVE_COUNTER), from, to).get(AccountActivityService.ACTIVE_COUNTER);
        return new KpiSource.Section(
            ACCOUNTS,
            List.of(
                new KpiSource.Tile("active_7d", (double) activity.activeAccounts(7), KpiSource.Unit.COUNT),
                new KpiSource.Tile("active_30d", (double) activity.activeAccounts(30), KpiSource.Unit.COUNT)
            ),
            List.of(KpiSource.Series.daily("active_daily", KpiSource.Unit.COUNT, from, to, day -> (double) daily.getOrDefault(day, 0L)))
        );
    }

    /** Je Kachel ein Messwert, einmal angemeldet; der Wert kommt aus dem Zwischenspeicher. */
    private void register(Overview overview) {
        for (KpiSource.Section section : overview.sections()) {
            for (KpiSource.Tile tile : section.tiles()) {
                String id = section.key() + "/" + tile.key();
                if (gauges.add(id)) {
                    Gauge.builder("gymprint.kpi", this, service -> service.value(section.key(), tile.key()))
                        .description("Kennzahl der Administration (#103)")
                        .tag("section", section.key())
                        .tag("key", tile.key())
                        .tag("unit", tile.unit().wire())
                        .register(meters);
                }
            }
        }
    }

    private double value(String section, String key) {
        try {
            return overview()
                .sections()
                .stream()
                .filter(candidate -> candidate.key().equals(section))
                .flatMap(candidate -> candidate.tiles().stream())
                .filter(tile -> tile.key().equals(key) && tile.value() != null)
                .mapToDouble(KpiSource.Tile::value)
                .findFirst()
                .orElse(Double.NaN);
        } catch (RuntimeException e) {
            return Double.NaN;
        }
    }

    /** Messwerte gleich beim Start anmelden, damit die Dashboards sie auch ohne Aufruf der Seite sehen. */
    @EventListener(ApplicationReadyEvent.class)
    void registerAtStartup() {
        try {
            overview();
        } catch (RuntimeException e) {
            LOG.warn("Kennzahlen beim Start nicht berechnet ({})", e.getClass().getSimpleName());
        }
    }
}
