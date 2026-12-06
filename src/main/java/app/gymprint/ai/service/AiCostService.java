package app.gymprint.ai.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiUsageCostStore;
import app.gymprint.ai.repository.AiUsageStore;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Lesen der KI-Kosten (#254, ADR 0110, FA-AI-19): für die Person ihr Verbrauch je Monat und Art samt heutigem
 * Kontingent ({@link #overview}), für die Administration die Kosten je Person eines Monats ({@link #month}). Monate gelten
 * in der Zeitzone der Person, wie die Tage beim Erfassen.
 */
@Service
@Transactional(readOnly = true)
public class AiCostService {

    /** So viele Monate zeigt „Verbrauch“ ohne Angabe. */
    static final int DEFAULT_MONTHS = 6;

    /** Höchstens so viele Monate je Abfrage. */
    static final int MAX_MONTHS = 24;

    private final AiUsageCostStore costs;
    private final AiUsageStore usage;
    private final AiModelConfigRepository configs;
    private final AiCostProperties properties;
    private final UserProfileService profiles;
    private final Clock clock;

    AiCostService(
        AiUsageCostStore costs,
        AiUsageStore usage,
        AiModelConfigRepository configs,
        AiCostProperties properties,
        UserProfileService profiles,
        Clock clock
    ) {
        this.costs = costs;
        this.usage = usage;
        this.configs = configs;
        this.properties = properties;
        this.profiles = profiles;
        this.clock = clock;
    }

    public record Tokens(long input, long cacheWrite, long cacheRead, long output) {
        static Tokens of(AiUsageCostStore.Tokens tokens) {
            return new Tokens(tokens.input(), tokens.cacheWrite(), tokens.cacheRead(), tokens.output());
        }

        static final Tokens NONE = new Tokens(0, 0, 0, 0);
    }

    /** Ein Monat; {@code unpricedCalls > 0} heißt: Kosten teilweise unbekannt. */
    public record Month(String month, long costMicros, int calls, int unpricedCalls, Tokens tokens) {}

    /** Eine Art im letzten Monat des Zeitraums. */
    public record Kind(String kind, long costMicros, int calls, int unpricedCalls) {}

    /** Heutiger Stand des Tageskontingents; {@code quota} leer ohne aktive Konfiguration. */
    public record Today(int runs, Integer quota) {}

    /**
     * Verbrauch der Person.
     *
     * @param currency Währung aller Beträge (Kosten beim Anbieter)
     * @param month letzter Monat des Zeitraums, zu dem {@code kinds} gehört
     * @param months alle Monate des Zeitraums, älteste zuerst, auch ohne Verbrauch
     */
    public record Overview(String currency, String month, List<Month> months, List<Kind> kinds, Today today, Instant generatedAt) {}

    /** Eine Person in der Administration, nur Konto-Angaben und Zahlen. */
    public record Person(String displayName, String email, long costMicros, int calls, int unpricedCalls, Tokens tokens) {}

    /** Kosten aller Personen in einem Monat (Kalendermonat der Person). */
    public record MonthReport(String month, String currency, long totalMicros, int unpricedCalls, List<Person> people) {}

    /** Verbrauch der Person von {@code from} bis {@code to} (Monate, beide eingeschlossen); leer = letzte sechs Monate. */
    public Overview overview(UUID ownerId, YearMonth from, YearMonth to) {
        ZoneId zone = zone(ownerId);
        Instant now = clock.instant();
        YearMonth current = YearMonth.from(LocalDate.ofInstant(now, zone));
        YearMonth last = to == null ? current : to;
        YearMonth first = from == null ? last.minusMonths(DEFAULT_MONTHS - 1L) : from;
        if (first.isAfter(last) || first.plusMonths(MAX_MONTHS).isBefore(last.plusMonths(1))) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.BAD_REQUEST, "error.ai.usageRange");
        }
        Map<String, Month> byMonth = new LinkedHashMap<>();
        for (YearMonth month = first; !month.isAfter(last); month = month.plusMonths(1)) {
            byMonth.put(month.toString(), new Month(month.toString(), 0, 0, 0, Tokens.NONE));
        }
        for (AiUsageCostStore.Sum sum : costs.monthly(ownerId, first.atDay(1), last.plusMonths(1).atDay(1))) {
            byMonth.put(sum.key(), new Month(sum.key(), sum.costMicros(), sum.calls(), sum.unpricedCalls(), Tokens.of(sum.tokens())));
        }
        List<Kind> kinds = new ArrayList<>();
        for (AiUsageCostStore.Sum sum : costs.byKind(ownerId, last.atDay(1), last.plusMonths(1).atDay(1))) {
            kinds.add(new Kind(sum.key(), sum.costMicros(), sum.calls(), sum.unpricedCalls()));
        }
        kinds.sort(java.util.Comparator.comparingLong(Kind::costMicros).reversed().thenComparing(Kind::kind));
        Integer quota = configs.findByPurposeAndActiveTrue(AiPurpose.CHAT).map(AiModelConfig::getDailyQuota).orElse(null);
        Today today = new Today(usage.runs(ownerId, LocalDate.ofInstant(now, zone)), quota);
        return new Overview(properties.currency(), last.toString(), List.copyOf(byMonth.values()), kinds, today, now);
    }

    /** Kosten je Person in einem Monat, teuerste zuerst; leer = laufender Monat (Europe/Berlin). */
    public MonthReport month(YearMonth month) {
        YearMonth chosen = month == null ? YearMonth.from(LocalDate.ofInstant(clock.instant(), AiUsage.ZONE)) : month;
        List<Person> people = costs
            .byPerson(chosen.atDay(1), chosen.plusMonths(1).atDay(1))
            .stream()
            .map(p -> new Person(p.displayName(), p.email(), p.costMicros(), p.calls(), p.unpricedCalls(), Tokens.of(p.tokens())))
            .toList();
        long total = people.stream().mapToLong(Person::costMicros).sum();
        int unpriced = people.stream().mapToInt(Person::unpricedCalls).sum();
        return new MonthReport(chosen.toString(), properties.currency(), total, unpriced, people);
    }

    /** Kosten eines Tages der Person in einer Währung (Millionstel), für die Abrechnung (#255, ADR 0112). */
    public record DayCost(LocalDate date, String currency, long costMicros) {}

    /** Kosten je Tag (Kalendertag in der Zeitzone der Person) von {@code from} bis vor {@code until}, älteste zuerst. */
    public List<DayCost> daily(UUID ownerId, LocalDate from, LocalDate until) {
        return costs.daily(ownerId, from, until).stream().map(day -> new DayCost(day.date(), day.currency(), day.costMicros())).toList();
    }

    /** Zeitzone der Person für Tagesgrenzen, ohne Angabe UTC (wie beim Erfassen der Kosten). */
    public ZoneId zoneOf(UUID ownerId) {
        return zone(ownerId);
    }

    private ZoneId zone(UUID ownerId) {
        ZoneId zone = profiles.timeZone(ownerId);
        return zone == null ? ZoneOffset.UTC : zone;
    }
}
