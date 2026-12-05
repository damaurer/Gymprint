package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Missbrauch melden (#88, FA-GYM-15, docs/02 §3.3 „GymAbuseReport“, ADR 0061): für ein Gym oder eine einzelne Änderung
 * im Verlauf, mit Grund aus fester Liste und optionalem Text. Die meldende Person steht nur intern an der Meldung
 * (Moderation in #90, bei Kontolöschung geleert). Eine weitere Meldung derselben Person zum selben Ziel ändert nur Grund
 * und Text der offenen. Kein Gym-Schreibzugriff: zählt nicht für das Tageslimit und geht auch bei Ausschluss.
 *
 * <p>Metriken: Zähler {@code gymprint.gym.abuse-reports} mit {@code reason}, Messwerte {@code …open} und
 * {@code …overdue} (offen seit mehr als 7 Tagen, docs/03 B6; Alarme in #124).
 */
@Service
public class GymAbuseReports {

    /** Gründe (Schlüssel {@code gyms.report.reason.<grund>} im Client). */
    public static final Set<String> REASONS = Set.of("wrong_data", "vandalism", "not_existing", "duplicate", "other");

    static final int MAX_TEXT = 1000;
    static final String METER = "gymprint.gym.abuse-reports";
    static final Duration OVERDUE = Duration.ofDays(7);

    /** Bestätigung an die meldende Person (ohne Person, ohne Text). */
    public record AbuseReportDto(UUID id, UUID gymId, UUID changeId, String reason, String status, Instant createdAt) {}

    private final GymChangeStore store;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final MeterRegistry meters;
    private final Clock clock;

    public GymAbuseReports(GymChangeStore store, GymStore gyms, GymAccessPolicy policy, MeterRegistry meters, Clock clock) {
        this.store = store;
        this.gyms = gyms;
        this.policy = policy;
        this.meters = meters;
        this.clock = clock;
        Gauge.builder(METER + ".open", store, s -> s.countOpenAbuseReports(null)).description("Offene Missbrauchsmeldungen zu Gyms").register(meters);
        Gauge.builder(METER + ".overdue", this, reports -> reports.store.countOpenAbuseReports(reports.clock.instant().minus(OVERDUE)))
            .description("Missbrauchsmeldungen, die seit mehr als 7 Tagen offen sind")
            .register(meters);
    }

    /** Meldet ein lesbares Gym oder eine Änderung darin (fremd oder unbekannt: 404); ungültiger Grund oder Text: 400. */
    @Transactional
    public AbuseReportDto report(UUID viewer, UUID gymId, UUID changeId, String reason, String text) {
        gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        if (changeId != null) {
            store.find(changeId).filter(row -> gymId.equals(row.gymId())).orElseThrow(NotFoundException::new);
        }
        if (reason == null || !REASONS.contains(reason)) {
            throw GymErrors.invalid();
        }
        String clean = text == null ? null : text.strip();
        if (clean != null && clean.isEmpty()) {
            clean = null;
        }
        if (clean != null && clean.length() > MAX_TEXT) {
            throw GymErrors.invalid();
        }
        Instant now = clock.instant();
        UUID id;
        var open = store.openAbuseReport(viewer, gymId, changeId);
        if (open.isPresent()) {
            id = open.get();
            store.updateAbuseReport(id, reason, clean, now);
        } else {
            id = UUID.randomUUID();
            store.insertAbuseReport(id, gymId, changeId, viewer, reason, clean, now);
            meters.counter(METER, "reason", reason).increment();
        }
        return new AbuseReportDto(id, gymId, changeId, reason, "open", now);
    }
}
