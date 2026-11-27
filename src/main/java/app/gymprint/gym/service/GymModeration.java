package app.gymprint.gym.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymContributionBan;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymContributionBanRepository;
import app.gymprint.gym.repository.GymModerationStore;
import app.gymprint.gym.repository.GymModerationStore.ReportRow;
import app.gymprint.gym.repository.GymModerationStore.ReviewRow;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.service.GymChangeService.GymChangeDto;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Moderation der Gym-Daten (#90, FA-ADM-08, FA-GYM-15, ADR 0063): Missbrauchsmeldungen mit Vorher und Nachher prüfen,
 * zurücksetzen („Rückgängig machen“, ohne Tageslimit) oder schließen („So lassen“), Prüfpunkte der
 * Auffälligkeitserkennung erledigen, Gyms sperren und entsperren, Personen befristet oder dauerhaft von der Gym-Pflege
 * ausschließen. Nur für {@code ROLE_ADMIN} ({@code /api/admin/**}).
 *
 * <p>Personen erscheinen nur als stabiles Pseudonym ({@code gym_moderation_subject}), nie mit Name oder ID; Homegyms
 * erscheinen nie. Jede Aktion steht im Protokoll der Administration ({@link AdminAuditService}) und, soweit sie ein Gym
 * betrifft, im Verlauf des Gyms als „von der Administration“ ({@link GymModerationScope}).
 */
@Service
public class GymModeration {

    /** Höchstens so viele Einträge je Liste. */
    public static final int MAX_ITEMS = 200;
    /** Längster Grund eines Ausschlusses (wie {@code gym_contribution_ban.reason}). */
    static final int MAX_REASON = 500;

    static final String TARGET_REPORT = "gym-abuse-report";
    static final String TARGET_REVIEW = "gym-review-item";
    static final String TARGET_GYM = "gym";
    static final String TARGET_BAN = "gym-contribution-ban";

    /** Zähler {@code gymprint.gym.moderation.actions} mit {@code action}. */
    static final String METER = "gymprint.gym.moderation.actions";

    /** Gym in einem Eintrag der Moderation. */
    public record GymRefDto(UUID id, String name, String city, String status) {}

    /**
     * Person hinter einer Änderung oder einem Prüfpunkt, nur als Pseudonym: {@code otherChanges} sind ihre weiteren
     * Einträge im Verlauf, {@code bannedUntil}/{@code banned} ihr geltender Ausschluss.
     */
    public record SubjectDto(String pseudonym, long otherChanges, boolean banned, Instant bannedUntil) {}

    /** Gemeldete Änderung bzw. gemeldetes Gym; {@code change} mit Vorher und Nachher, wenn eine Änderung gemeldet ist. */
    public record ReportItemDto(UUID id, Instant createdAt, GymRefDto gym, String reason, String text, GymChangeDto change, SubjectDto subject) {}

    /** Hinweis der Auffälligkeitserkennung (#88). */
    public record AnomalyItemDto(
        UUID id,
        Instant createdAt,
        String kind,
        GymRefDto gym,
        UUID equipmentId,
        String equipmentName,
        Map<String, Object> detail,
        SubjectDto subject
    ) {}

    public record QueueDto(List<ReportItemDto> reports, List<AnomalyItemDto> anomalies) {}

    /** Ergebnis von „Rückgängig machen“ bzw. „So lassen“. */
    public record ReportResultDto(UUID id, String resolution, GymChangeDto change) {}

    public record BanDto(UUID id, String pseudonym, String reason, Instant until, Instant createdAt) {}

    private final GymModerationStore store;
    private final GymChangeStore changeStore;
    private final GymChangeService history;
    private final GymChangeReverts reverts;
    private final GymRepository gyms;
    private final GymContributionBanRepository bans;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final MeterRegistry meters;
    private final JsonMapper json;
    private final Clock clock;

    public GymModeration(
        GymModerationStore store,
        GymChangeStore changeStore,
        GymChangeService history,
        GymChangeReverts reverts,
        GymRepository gyms,
        GymContributionBanRepository bans,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        MeterRegistry meters,
        JsonMapper json,
        Clock clock
    ) {
        this.store = store;
        this.changeStore = changeStore;
        this.history = history;
        this.reverts = reverts;
        this.gyms = gyms;
        this.bans = bans;
        this.changes = changes;
        this.audit = audit;
        this.meters = meters;
        this.json = json;
        this.clock = clock;
        Gauge.builder(GymAbuseReports.METER + ".oldest-age", this, moderation -> moderation.oldestReportAgeSeconds())
            .description("Alter der ältesten offenen Missbrauchsmeldung in Sekunden")
            .baseUnit("seconds")
            .register(meters);
    }

    /** Offene Punkte der Moderation (Zahl in der Navigation „Moderation · n“). */
    @Transactional(readOnly = true)
    public long openItems() {
        return store.countOpenReports() + store.countOpenReviews();
    }

    double oldestReportAgeSeconds() {
        return store.oldestOpenReport().map(oldest -> (double) Duration.between(oldest, clock.instant()).toSeconds()).orElse(0d);
    }

    /** Offene Meldungen und Hinweise, älteste zuerst (ADR 0063; alte Meldungen fallen nicht hinter die Grenze). */
    @Transactional
    public QueueDto queue() {
        List<ReportRow> reports = store.openReports(MAX_ITEMS);
        List<ReviewRow> reviews = store.openReviews(MAX_ITEMS);
        Set<UUID> persons = new HashSet<>();
        reports.stream().map(ReportRow::changedBy).filter(Objects::nonNull).forEach(persons::add);
        reviews.stream().map(ReviewRow::subjectId).filter(Objects::nonNull).forEach(persons::add);
        Map<UUID, SubjectDto> subjects = subjects(persons);
        List<ReportItemDto> reportItems = reports
            .stream()
            .map(row ->
                new ReportItemDto(
                    row.id(),
                    row.createdAt(),
                    new GymRefDto(row.gymId(), row.gymName(), row.gymCity(), row.gymStatus()),
                    row.reason(),
                    row.text(),
                    row.changeId() == null ? null : changeStore.find(row.changeId()).map(history::dto).orElse(null),
                    row.changedBy() == null ? null : subjects.get(row.changedBy())
                )
            )
            .toList();
        List<AnomalyItemDto> anomalyItems = reviews
            .stream()
            .map(row ->
                new AnomalyItemDto(
                    row.id(),
                    row.createdAt(),
                    row.kind(),
                    row.gymId() == null ? null : new GymRefDto(row.gymId(), row.gymName(), row.gymCity(), row.gymStatus()),
                    row.equipmentId(),
                    row.equipmentName(),
                    detail(row.detail()),
                    row.subjectId() == null ? null : subjects.get(row.subjectId())
                )
            )
            .toList();
        return new QueueDto(reportItems, anomalyItems);
    }

    /**
     * „Rückgängig machen“: nimmt die gemeldete Änderung zurück, ohne Tageslimit und ohne Ausschluss, und erledigt die
     * Meldung (samt weiteren offenen Meldungen derselben Änderung). Hat sich der Wert seither geändert: 409
     * {@code gym-change-conflict}, außer {@code force}. Eine schon zurückgenommene Änderung erledigt die Meldung nur.
     */
    @Transactional
    public ReportResultDto revert(UUID adminId, UUID reportId, boolean force) {
        ReportRow report = openReport(reportId);
        if (report.changeId() == null) {
            throw GymErrors.changeNotRevertible();
        }
        GymChangeStore.ChangeRow change = changeStore.find(report.changeId()).orElseThrow(NotFoundException::new);
        GymChangeDto result;
        if (change.undoneBy() != null) {
            result = history.dto(change);
        } else {
            GymChangeReverts.Outcome outcome = GymModerationScope.run(adminId, () -> reverts.revert(adminId, report.changeId(), force));
            if (outcome.conflict()) {
                throw GymErrors.changeConflict(outcome.change(), outcome.later());
            }
            result = outcome.change();
        }
        closeReports(report, "reverted");
        audit.record(adminId, "gym.report.revert", TARGET_REPORT, reportId, "change=" + report.changeId() + ";gym=" + report.gymId());
        count("revert");
        return new ReportResultDto(reportId, "reverted", result);
    }

    /** „So lassen“: erledigt die Meldung, der Wert bleibt; steht im Verlauf des Gyms als „von der Administration“. */
    @Transactional
    public ReportResultDto keep(UUID adminId, UUID reportId) {
        ReportRow report = openReport(reportId);
        GymChangeStore.ChangeRow change = report.changeId() == null ? null : changeStore.find(report.changeId()).orElse(null);
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("reason", report.reason());
        if (change != null) {
            value.put("changeId", change.id().toString());
        }
        GymModerationScope.run(adminId, () ->
            history.record(adminId, new GymChangeService.Change(report.gymId(), null, change == null ? null : change.equipmentId(), GymChangeService.MODERATION_KEPT, null, value))
        );
        closeReports(report, "kept");
        audit.record(adminId, "gym.report.keep", TARGET_REPORT, reportId, "gym=" + report.gymId());
        count("keep");
        return new ReportResultDto(reportId, "kept", change == null ? null : history.dto(change));
    }

    /** Prüfpunkt erledigen ({@code done}) oder verwerfen ({@code dismissed}, kein Missbrauch). */
    @Transactional
    public void closeAnomaly(UUID adminId, UUID reviewId, boolean dismissed) {
        store.review(reviewId).orElseThrow(NotFoundException::new);
        String status = dismissed ? "dismissed" : "done";
        if (!store.closeReview(reviewId, status, clock.instant())) {
            throw GymErrors.moderationClosed();
        }
        audit.record(adminId, "gym.anomaly." + status, TARGET_REVIEW, reviewId, null);
        count("anomaly-" + status);
    }

    /**
     * Gym sperren bzw. entsperren: gesperrte Gyms bleiben sichtbar mit Kennzeichen, ändern lässt sich nichts mehr (409
     * {@code gym-not-active} an allen Schreibwegen). Mit {@code reportId} erledigt das Sperren die Meldung.
     */
    @Transactional
    public GymRefDto block(UUID adminId, UUID gymId, boolean blocked, UUID reportId) {
        Gym gym = publicGym(gymId);
        if (gym.getStatus() == GymStatus.MERGED) {
            throw GymErrors.mergeTarget();
        }
        if ((gym.getStatus() == GymStatus.BLOCKED) != blocked) {
            gym.changeBlocked(blocked);
            Gym saved = gyms.saveAndFlush(gym);
            changes.recordScoped(GymService.scope(gymId), GymService.ENTITY, gymId, SyncChangeKind.UPDATED, saved.getVersion());
            GymModerationScope.run(adminId, () ->
                history.record(
                    adminId,
                    new GymChangeService.Change(
                        gymId,
                        null,
                        null,
                        blocked ? GymChangeService.GYM_BLOCKED : GymChangeService.GYM_UNBLOCKED,
                        Map.of("status", blocked ? GymStatus.ACTIVE.wire() : GymStatus.BLOCKED.wire()),
                        Map.of("status", saved.getStatus().wire())
                    )
                )
            );
            audit.record(adminId, blocked ? "gym.block" : "gym.unblock", TARGET_GYM, gymId, null);
            count(blocked ? "block" : "unblock");
        }
        if (blocked && reportId != null) {
            ReportRow report = openReport(reportId);
            if (!gymId.equals(report.gymId())) {
                throw new NotFoundException();
            }
            closeReports(report, "blocked");
        }
        return new GymRefDto(gym.getId(), gym.getName(), gym.getCity(), gym.getStatus().wire());
    }

    /** Geltende Ausschlüsse, neueste zuerst, nur mit Pseudonym. */
    @Transactional
    public List<BanDto> bans() {
        return store
            .activeBans(clock.instant(), MAX_ITEMS)
            .stream()
            .map(row -> new BanDto(row.id(), store.pseudonym(row.ownerId()), row.reason(), row.until(), row.createdAt()))
            .toList();
    }

    /**
     * Schließt die Person hinter {@code pseudonym} von der Gym-Pflege aus, bis {@code until} (leer = dauerhaft). Wirksam
     * über {@link GymWriteGuard} an jedem Schreibweg. Unbekanntes Pseudonym: 404; Ende in der Vergangenheit oder Grund
     * fehlt bzw. zu lang: 400.
     */
    @Transactional
    public BanDto ban(UUID adminId, String pseudonym, String reason, Instant until) {
        UUID person = store.person(pseudonym == null ? "" : pseudonym.strip()).orElseThrow(NotFoundException::new);
        String clean = reason == null ? "" : reason.strip();
        Instant now = clock.instant();
        if (clean.isEmpty() || clean.length() > MAX_REASON || (until != null && !until.isAfter(now))) {
            throw GymErrors.invalid();
        }
        GymContributionBan saved = bans.saveAndFlush(new GymContributionBan(UUID.randomUUID(), person, clean, until));
        audit.record(adminId, "gym.ban", TARGET_BAN, saved.getId(), until == null ? "until=permanent" : "until=" + until);
        count("ban");
        return new BanDto(saved.getId(), store.pseudonym(person), saved.getReason(), saved.getUntil(), saved.getCreatedAt());
    }

    /** Hebt einen Ausschluss sofort auf (bleibt als Eintrag erhalten). */
    @Transactional
    public void lift(UUID adminId, UUID banId) {
        UUID owner = store.banOwner(banId).orElseThrow(NotFoundException::new);
        GymContributionBan ban = bans.requireOwned(banId, owner);
        Instant now = clock.instant();
        if (!ban.activeAt(now)) {
            return;
        }
        ban.lift(now);
        bans.saveAndFlush(ban);
        audit.record(adminId, "gym.ban.lift", TARGET_BAN, banId, null);
        count("lift");
    }

    private ReportRow openReport(UUID reportId) {
        ReportRow report = store.lockReport(reportId).orElseThrow(NotFoundException::new);
        if (!"open".equals(store.reportStatus(reportId).orElse(null))) {
            throw GymErrors.moderationClosed();
        }
        return report;
    }

    private void closeReports(ReportRow report, String resolution) {
        Instant now = clock.instant();
        store.closeReport(report.id(), resolution, now);
        if (report.changeId() != null) {
            store.closeReportsOfChange(report.changeId(), resolution, now);
        }
    }

    private Gym publicGym(UUID gymId) {
        Gym gym = gyms.findById(gymId).orElseThrow(NotFoundException::new);
        if (gym.getKind() != GymKind.PUBLIC) {
            throw new NotFoundException();
        }
        return gym;
    }

    private Map<UUID, SubjectDto> subjects(Set<UUID> persons) {
        Map<UUID, Long> counts = store.changeCounts(persons);
        Map<UUID, Instant> banned = new HashMap<>();
        Set<UUID> permanent = new HashSet<>();
        for (GymModerationStore.BanRow ban : store.activeBans(clock.instant(), Integer.MAX_VALUE)) {
            if (!persons.contains(ban.ownerId())) {
                continue;
            }
            if (ban.until() == null) {
                permanent.add(ban.ownerId());
            } else {
                banned.merge(ban.ownerId(), ban.until(), (a, b) -> a.isAfter(b) ? a : b);
            }
        }
        Map<UUID, SubjectDto> result = new HashMap<>();
        for (UUID person : persons) {
            long changesOfPerson = counts.getOrDefault(person, 0L);
            boolean isBanned = permanent.contains(person) || banned.containsKey(person);
            result.put(
                person,
                new SubjectDto(store.pseudonym(person), Math.max(0, changesOfPerson - 1), isBanned, permanent.contains(person) ? null : banned.get(person))
            );
        }
        return result;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> detail(String text) {
        return text == null ? Map.of() : json.readValue(text, LinkedHashMap.class);
    }

    private void count(String action) {
        meters.counter(METER, "action", action).increment();
    }

    /** Für {@link GymMerge} und Tests: erledigt offene Meldungen eines Gyms. */
    int closeReportsOfGym(UUID gymId, String resolution) {
        return store.closeReportsOfGym(gymId, resolution, clock.instant());
    }
}
