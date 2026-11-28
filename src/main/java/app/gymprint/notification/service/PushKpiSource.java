package app.gymprint.notification.service;

import app.gymprint.admin.service.KpiSource;
import app.gymprint.repository.DailyCounterStore;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Push auf der Kennzahlenseite (#103, FA-ADM-05, #91): Zustellquote (angenommen durch den Push-Dienst geteilt durch alle
 * Zustellversuche, ungültige Abonnements eingeschlossen) und Zustellungen je Tag. Nur Tagessummen, kein Gerät.
 */
@Component
class PushKpiSource implements KpiSource {

    static final String DELIVERED = PushDispatcher.DELIVERY_COUNTER + "delivered";
    static final String GONE = PushDispatcher.DELIVERY_COUNTER + "gone";
    static final String FAILED = PushDispatcher.DELIVERY_COUNTER + "failed";

    private final DailyCounterStore counters;

    PushKpiSource(DailyCounterStore counters) {
        this.counters = counters;
    }

    @Override
    public int order() {
        return 30;
    }

    @Override
    public Section section(LocalDate from, LocalDate to) {
        Map<String, Map<LocalDate, Long>> series = counters.series(List.of(DELIVERED, GONE, FAILED), from, to);
        Map<LocalDate, Long> delivered = series.get(DELIVERED);
        long deliveredSum = sum(delivered);
        long total = deliveredSum + sum(series.get(GONE)) + sum(series.get(FAILED));
        return new Section(
            "push",
            List.of(new Tile("delivery_rate_30d", KpiSource.percent(deliveredSum, total), Unit.PERCENT), new Tile("deliveries_30d", (double) total, Unit.COUNT)),
            List.of(
                Series.daily("delivery_rate", Unit.PERCENT, from, to, day -> KpiSource.percent(delivered.getOrDefault(day, 0L), all(series, day))),
                Series.daily("deliveries", Unit.COUNT, from, to, day -> (double) all(series, day))
            )
        );
    }

    private static long all(Map<String, Map<LocalDate, Long>> series, LocalDate day) {
        return series.values().stream().mapToLong(values -> values.getOrDefault(day, 0L)).sum();
    }

    private static long sum(Map<LocalDate, Long> values) {
        return values.values().stream().mapToLong(Long::longValue).sum();
    }
}
