package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentStatusReport;
import app.gymprint.gym.domain.GymEquipment;
import app.gymprint.gym.repository.EquipmentStatusReportRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.GymEquipmentRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Wirksamkeit von Gerätemeldungen (#87, FA-GYM-13, E-18, ADR 0060, ADR 0119). Eine Meldung „defekt“ oder „nicht mehr
 * da“ gilt für die meldende Person sofort. „Defekt“ wird für alle wirksam,
 *
 * <ul>
 *   <li>sobald eine zweite Person das Gerät meldet (auch über „Ja, noch defekt“ oder „nicht mehr da“); mehrere Meldungen
 *       derselben Person zählen einmal, weil es je Person und Gerät höchstens eine offene Meldung gibt,
 *   <li>sonst nach {@link EquipmentReportProperties#effectiveAfter()} ohne Widerspruch (stündlicher Lauf mit ShedLock),
 *   <li>im Homegym sofort (docs/03 A9a.1a).
 * </ul>
 *
 * „Nicht mehr da“ (auch „falsch zugeordnet“) ist eine Stimme zum Entfernen (ADR 0119): für alle wirksam erst, wenn
 * {@link EquipmentReportProperties#removalVotes()} Personen mit Bezug zum Gym ({@link EquipmentStore#removalVotes})
 * so gemeldet haben, ohne Wartezeit; im Homegym sofort. Sofort entfernen dürfen nur die Administration und wer das Gerät
 * hinzugefügt hat ({@code GymEquipmentService}).
 *
 * Widerspruch ist „Ja“, „Läuft wieder“ oder eine erfolgreich protokollierte Übung am einzigen passenden Gerät durch eine
 * andere Person innerhalb der Frist; er schließt die offenen Meldungen. Jede Statusänderung schreibt den wirksamen Status
 * am Gerät, einen Eintrag im Änderungsverlauf und merkt das Gym für die Ausführbarkeit vor (daraus folgt
 * {@code GymExecutabilityChanged}). Der gemeldete Status bei mehreren Personen ist der zuletzt gemeldete.
 */
@Service
public class EquipmentReports {

    /** Zähler {@code gymprint.gym.equipment.reports} mit {@code event}. */
    static final String REPORTS_METER = "gymprint.gym.equipment.reports";

    private final EquipmentStatusReportRepository reports;
    private final EquipmentStore store;
    private final GymEquipmentRepository equipment;
    private final GymChangeService history;
    private final SyncChangeRecorder changes;
    private final GymExecutability executability;
    private final EquipmentReportProperties properties;
    private final MeterRegistry meters;
    private final Clock clock;
    private final TransactionTemplate perEquipment;
    private final AtomicLong pending = new AtomicLong();
    private final ApplicationEventPublisher events;

    public EquipmentReports(
        EquipmentStatusReportRepository reports,
        EquipmentStore store,
        GymEquipmentRepository equipment,
        GymChangeService history,
        SyncChangeRecorder changes,
        GymExecutability executability,
        EquipmentReportProperties properties,
        MeterRegistry meters,
        Clock clock,
        PlatformTransactionManager transactions,
        ApplicationEventPublisher events
    ) {
        this.events = events;
        this.reports = reports;
        this.store = store;
        this.equipment = equipment;
        this.history = history;
        this.changes = changes;
        this.executability = executability;
        this.properties = properties;
        this.meters = meters;
        this.clock = clock;
        this.perEquipment = new TransactionTemplate(transactions);
        this.perEquipment.setPropagationBehavior(TransactionTemplate.PROPAGATION_REQUIRES_NEW);
        Gauge.builder(REPORTS_METER + ".pending", pending, AtomicLong::get).description("Offene Gerätemeldungen").register(meters);
    }

    /** Ab wann eine offene Meldung, die {@code since} begann, ohne Widerspruch für alle gilt. */
    public Instant effectiveFrom(Instant since) {
        return since.plus(properties.effectiveAfter());
    }

    /**
     * Meldung „defekt“ oder „nicht mehr da“ einer Person (Tageslimit zählt der Aufrufer). {@code reportedAt} kommt aus
     * dem Client (Warteschlange) oder ist jetzt.
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public GymEquipment report(UUID viewer, GymEquipment item, EquipmentStatus status, Instant reportedAt, boolean homegym) {
        Instant now = clock.instant();
        Instant at = reportedAt == null || reportedAt.isAfter(now) ? now : reportedAt;
        Optional<EquipmentStatusReport> own = reports.findOpen(item.getId(), viewer);
        if (own.isPresent()) {
            own.get().changeReportedStatus(status, at);
            reports.saveAndFlush(own.get());
        } else {
            reports.saveAndFlush(new EquipmentStatusReport(UUID.randomUUID(), item.getId(), viewer, status, at));
            count("opened");
        }
        List<EquipmentStatusReport> open = reports.findPending(item.getId());
        if (homegym) {
            return makeEffective(viewer, item, open, open.getLast().getReportedStatus(), "home");
        }
        if (store.removalVotes(List.of(item.getId())).getOrDefault(item.getId(), 0) >= properties.removalVotes()) {
            // Genug Stimmen zum Entfernen (ADR 0119): alle offenen Meldungen sind damit erledigt
            return makeEffective(viewer, item, open, EquipmentStatus.REMOVED, "voted");
        }
        List<EquipmentStatusReport> defective = withStatus(open, EquipmentStatus.DEFECTIVE);
        if (!defective.isEmpty() && reporters(open) >= 2) {
            // Zwei Personen halten das Gerät für nicht nutzbar: „defekt“ gilt; Stimmen zum Entfernen bleiben offen
            return makeEffective(viewer, item, defective, EquipmentStatus.DEFECTIVE, "confirmed", reporters(open) - 1);
        }
        // gilt sofort nur für die meldende Person: nur für sie kann ein Planvorschlag entstehen (#109)
        events.publishEvent(new EquipmentReported(viewer, item.getGymId()));
        return changed(item, now);
    }

    /**
     * Widerspruch der Person ({@code viewer}): schließt offene Meldungen anderer als widersprochen und die eigene offene
     * Meldung als erledigt. Liefert das Gerät mit neuem Stand oder leer, wenn es nichts zu widersprechen gab.
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public Optional<GymEquipment> dispute(UUID viewer, GymEquipment item) {
        return dispute(viewer, item, null);
    }

    /**
     * Wie {@link #dispute(UUID, GymEquipment)}, aber nur für Meldungen bis {@code observedAt} (Ende des Trainings, aus
     * dem der Widerspruch folgt): Wer vor der Meldung am Gerät trainiert hat, widerspricht ihr nicht, auch wenn die
     * Einheit erst danach ankommt. {@code null} heißt jetzt.
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public Optional<GymEquipment> dispute(UUID viewer, GymEquipment item, Instant observedAt) {
        List<EquipmentStatusReport> open = reports
            .findPending(item.getId())
            .stream()
            .filter(report -> observedAt == null || !report.getReportedAt().isAfter(observedAt))
            .toList();
        if (open.isEmpty()) {
            return Optional.empty();
        }
        Instant now = clock.instant();
        for (EquipmentStatusReport report : open) {
            if (viewer != null && viewer.equals(report.getReportedBy())) {
                report.close(now);
            } else {
                report.dispute(now);
                count("disputed");
            }
            reports.saveAndFlush(report);
        }
        return Optional.of(changed(item, now));
    }

    /**
     * Stündlicher Lauf: Meldungen ohne Widerspruch, deren Wartezeit abgelaufen ist, werden für alle wirksam. Je Gerät
     * eine eigene Transaktion, damit ein Fehler die übrigen nicht aufhält. Liefert die Zahl der geänderten Geräte.
     */
    @Scheduled(cron = "${gymprint.gym.reports.cron}", zone = "UTC")
    @SchedulerLock(name = "gym-equipment-reports", lockAtMostFor = "PT30M")
    void applyDueJob() {
        applyDue();
    }

    /** Wie der stündliche Lauf, ohne Sperre (Tests). */
    public int applyDue() {
        Instant before = clock.instant().minus(properties.effectiveAfter());
        int applied = 0;
        for (UUID id : reports.findEquipmentDue(EquipmentStatus.DEFECTIVE, before)) {
            Boolean done = perEquipment.execute(status -> {
                GymEquipment item = equipment.findById(id).orElse(null);
                if (item == null) {
                    return false;
                }
                // Nur „defekt“ läuft ab; „nicht mehr da“ braucht Stimmen (ADR 0119)
                List<EquipmentStatusReport> open = withStatus(reports.findPending(id), EquipmentStatus.DEFECTIVE);
                if (open.isEmpty() || open.getFirst().getReportedAt().isAfter(before)) {
                    return false;
                }
                makeEffective(null, item, open, EquipmentStatus.DEFECTIVE, "expired");
                return true;
            });
            if (Boolean.TRUE.equals(done)) {
                applied++;
            }
        }
        pending.set(reports.countPending());
        return applied;
    }

    private GymEquipment makeEffective(UUID actor, GymEquipment item, List<EquipmentStatusReport> open, EquipmentStatus status, String reason) {
        return makeEffective(actor, item, open, status, reason, (int) Math.max(0, reporters(open) - 1));
    }

    /**
     * Macht die Meldungen {@code open} mit {@code status} wirksam: Status am Gerät, Verlauf, Änderungsfolge,
     * Ausführbarkeit. {@code confirmations} = weitere Personen neben der ersten.
     */
    private GymEquipment makeEffective(UUID actor, GymEquipment item, List<EquipmentStatusReport> open, EquipmentStatus status, String reason, long confirmationCount) {
        Instant now = clock.instant();
        int confirmations = (int) Math.max(0, confirmationCount);
        for (EquipmentStatusReport report : open) {
            report.effective(now, confirmations);
            reports.saveAndFlush(report);
        }
        String old = item.getStatus().wire();
        item.changeStatus(status, now);
        item.reportsChanged(now);
        GymEquipment saved = equipment.saveAndFlush(item);
        if (!old.equals(status.wire())) {
            Map<String, Object> newValue = new LinkedHashMap<>();
            newValue.put("status", status.wire());
            newValue.put("reason", reason);
            history.record(
                actor,
                new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_STATUS_CHANGED, Map.of("status", old), newValue)
            );
            executability.markDue(List.of(saved.getGymId()));
        }
        changes.recordScoped(GymService.scope(saved.getGymId()), GymEquipmentService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        count("effective_" + reason);
        return saved;
    }

    /** Offener Stand geändert: neue Version für alle Mitglieder (sie sehen „gemeldet: defekt · wirksam ab …“). */
    private GymEquipment changed(GymEquipment item, Instant now) {
        item.reportsChanged(now);
        GymEquipment saved = equipment.saveAndFlush(item);
        changes.recordScoped(GymService.scope(saved.getGymId()), GymEquipmentService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return saved;
    }

    private static long reporters(List<EquipmentStatusReport> open) {
        return open.stream().map(EquipmentStatusReport::getReportedBy).filter(Objects::nonNull).distinct().count();
    }

    private static List<EquipmentStatusReport> withStatus(List<EquipmentStatusReport> open, EquipmentStatus status) {
        return open.stream().filter(report -> report.getReportedStatus() == status).toList();
    }

    private void count(String event) {
        meters.counter(REPORTS_METER, "event", event).increment();
    }
}
