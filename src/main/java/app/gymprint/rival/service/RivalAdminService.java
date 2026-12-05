package app.gymprint.rival.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalAdminStore;
import app.gymprint.rival.repository.RivalAdminStore.ExclusionRow;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReactionStore.AdminTemplateRow;
import app.gymprint.rival.repository.RivalReactionStore.TemplateRow;
import app.gymprint.rival.repository.RivalReportStore;
import app.gymprint.rival.repository.RivalReportStore.AdminReportRow;
import app.gymprint.rival.repository.RivalSubjectStore;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Administration des Kontrahenten-Modus (#121, FA-RIVAL-14, FA-RIVAL-21, FA-RIVAL-22, docs/07 12.4, 12.5, ADR 0094):
 * Reaktionsvorlagen pflegen und sortieren, Meldungen bearbeiten, Personen befristet oder dauerhaft ausschließen.
 *
 * <p>Personen erscheinen nur als Nummer ({@link RivalSubjectStore}); kein Name, kein Verlauf, keine Verbindung verlässt
 * diesen Dienst. Jede Änderung steht im Änderungsprotokoll der Administration ({@link AdminAuditService}), nur mit
 * Verweisen und Zahlen.
 */
@Service
public class RivalAdminService {

    private static final Logger LOG = LoggerFactory.getLogger(RivalAdminService.class);

    public static final String TEMPLATE_TARGET = "rival_reaction_template";
    public static final String SUBJECT_TARGET = "rival_subject";
    public static final String REPORT_TARGET = "rival_report";
    static final List<String> OCCASIONS = List.of(RivalEventStore.STARTED, RivalEventStore.RECORD);
    /** Wie die Spalten in {@code rival_reaction_template}. */
    static final int MAX_TEXT = 120;
    static final int MAX_EMOJI = 16;
    public static final int MAX_REASON = 500;
    static final int LIST_LIMIT = 200;

    private final RivalReactionStore reactions;
    private final RivalReportStore reports;
    private final RivalSubjectStore subjects;
    private final RivalAdminStore store;
    private final RivalProfileRepository profiles;
    private final RivalProperties properties;
    private final AdminAuditService audit;
    private final SyncChangeRecorder changes;
    private final MessageSource messages;
    private final Clock clock;

    RivalAdminService(
        RivalReactionStore reactions,
        RivalReportStore reports,
        RivalSubjectStore subjects,
        RivalAdminStore store,
        RivalProfileRepository profiles,
        RivalProperties properties,
        AdminAuditService audit,
        SyncChangeRecorder changes,
        MessageSource messages,
        Clock clock
    ) {
        this.reactions = reactions;
        this.reports = reports;
        this.subjects = subjects;
        this.store = store;
        this.profiles = profiles;
        this.properties = properties;
        this.audit = audit;
        this.changes = changes;
        this.messages = messages;
        this.clock = clock;
    }

    // --- Vorlagen

    /** Die sechs Fassungen einer Vorlage, Zeilen Deutsch und Englisch, Spalten neutral, weiblich, männlich. */
    public record TemplateTexts(String deNeutral, String deFemale, String deMale, String enNeutral, String enFemale, String enMale) {}

    /** Vorlage für {@code AdminReaktionen}; {@code used}: schon in einer Reaktion, daher nicht löschbar. */
    public record TemplateDto(UUID id, String occasion, int position, String emoji, boolean active, TemplateTexts texts, long version, boolean used) {}

    /**
     * Alle Vorlagen beider Anlässe, dazu wie die Benachrichtigung einer Reaktion aussieht ({@code pushFormat} je Sprache mit
     * Platzhalter {@code {0}}) und wie viele Vorlagen als Aktionen erscheinen.
     */
    public record TemplatesDto(List<TemplateDto> templates, Map<String, String> pushFormat, int notificationActions) {}

    @Transactional(readOnly = true)
    public TemplatesDto templates() {
        List<TemplateDto> result = reactions.allTemplates().stream().map(RivalAdminService::dto).toList();
        return new TemplatesDto(
            result,
            Map.of("de", pushFormat(Locale.GERMAN), "en", pushFormat(Locale.ENGLISH)),
            properties.reactions().notificationActions()
        );
    }

    /** Neue Vorlage am Ende ihres Anlasses; alle sechs Fassungen sind Pflicht. */
    @Transactional
    public TemplateDto createTemplate(UUID actorId, String occasion, String emoji, boolean active, TemplateTexts texts) {
        if (!OCCASIONS.contains(occasion)) {
            throw RivalErrors.templateInvalid("occasion");
        }
        TemplateRow row = row(UUID.randomUUID(), occasion, emoji, active, texts);
        reactions.insertTemplate(row, clock.instant());
        audit.record(actorId, "rival.template.create", TEMPLATE_TARGET, row.id(), "occasion=" + occasion + ",active=" + active);
        return find(row.id());
    }

    /**
     * Ändert Emoji, Schalter „Aktiv“ und Texte. Der Anlass bleibt. Abschalten der letzten aktiven Vorlage eines Anlasses
     * ergibt 409. Wirkt sofort: Benachrichtigungen und Reaktionsblatt lesen die Vorlagen bei jedem Aufruf neu.
     */
    @Transactional
    public TemplateDto updateTemplate(UUID actorId, UUID id, long version, String emoji, boolean active, TemplateTexts texts) {
        TemplateRow before = reactions.template(id).orElseThrow(NotFoundException::new);
        // Sperrt die Vorlagen des Anlasses: zwei gleichzeitige Abschaltungen dürfen nicht beide die letzte aktive treffen
        reactions.lockOccasion(before.occasion());
        if (!active && before.active() && reactions.countActive(before.occasion(), id) == 0) {
            throw RivalErrors.templateLastActive();
        }
        TemplateRow after = row(id, before.occasion(), emoji, active, texts);
        if (!reactions.updateTemplate(after, version, clock.instant())) {
            throw new ObjectOptimisticLockingFailureException(TEMPLATE_TARGET, id);
        }
        audit.record(actorId, "rival.template.update", TEMPLATE_TARGET, id, String.join(",", changedFields(before, after)));
        return find(id);
    }

    /** Neue Reihenfolge eines Anlasses; {@code ids} nennt genau seine Vorlagen (sonst 409, neu laden). */
    @Transactional
    public TemplatesDto reorder(UUID actorId, String occasion, List<UUID> ids) {
        if (!OCCASIONS.contains(occasion)) {
            throw RivalErrors.templateInvalid("occasion");
        }
        List<UUID> current = reactions.lockOccasion(occasion);
        if (ids.size() != current.size() || !new HashSet<>(ids).equals(new HashSet<>(current))) {
            throw RivalErrors.templateOrder();
        }
        if (!ids.equals(current)) {
            Instant now = clock.instant();
            for (int i = 0; i < ids.size(); i++) {
                reactions.changePosition(ids.get(i), i + 1, now);
            }
            audit.record(actorId, "rival.template.reorder", TEMPLATE_TARGET, null, "occasion=" + occasion + ",count=" + ids.size());
        }
        return templates();
    }

    /**
     * Löscht eine Vorlage, die noch keine Reaktion genutzt hat; sonst 409 (abschalten genügt, FA-RIVAL-14). Die letzte
     * aktive Vorlage eines Anlasses bleibt.
     */
    @Transactional
    public void deleteTemplate(UUID actorId, UUID id) {
        TemplateRow template = reactions.template(id).orElseThrow(NotFoundException::new);
        reactions.lockOccasion(template.occasion());
        if (reactions.templateUsed(id)) {
            throw RivalErrors.templateInUse();
        }
        if (template.active() && reactions.countActive(template.occasion(), id) == 0) {
            throw RivalErrors.templateLastActive();
        }
        reactions.deleteTemplate(id);
        audit.record(actorId, "rival.template.delete", TEMPLATE_TARGET, id, "occasion=" + template.occasion());
    }

    private TemplateDto find(UUID id) {
        return reactions.allTemplates().stream().filter(row -> row.template().id().equals(id)).map(RivalAdminService::dto).findFirst().orElseThrow(NotFoundException::new);
    }

    private static TemplateDto dto(AdminTemplateRow row) {
        TemplateRow t = row.template();
        return new TemplateDto(
            t.id(),
            t.occasion(),
            t.position(),
            t.emoji(),
            t.active(),
            new TemplateTexts(t.deNeutral(), t.deFemale(), t.deMale(), t.enNeutral(), t.enFemale(), t.enMale()),
            row.version(),
            row.used()
        );
    }

    /** Prüft und bereinigt die Eingaben; die erste fehlende oder zu lange Fassung nennt ihr Feld. */
    static TemplateRow row(UUID id, String occasion, String emoji, boolean active, TemplateTexts texts) {
        if (texts == null) {
            throw RivalErrors.templateInvalid("deNeutral");
        }
        String cleanEmoji = emoji == null || emoji.isBlank() ? null : emoji.strip();
        if (cleanEmoji != null && cleanEmoji.length() > MAX_EMOJI) {
            throw RivalErrors.templateInvalid("emoji");
        }
        return new TemplateRow(
            id,
            occasion,
            0,
            cleanEmoji,
            active,
            text("deNeutral", texts.deNeutral()),
            text("deFemale", texts.deFemale()),
            text("deMale", texts.deMale()),
            text("enNeutral", texts.enNeutral()),
            text("enFemale", texts.enFemale()),
            text("enMale", texts.enMale())
        );
    }

    private static String text(String field, String value) {
        String clean = value == null ? "" : value.strip();
        if (clean.isEmpty() || clean.length() > MAX_TEXT) {
            throw RivalErrors.templateInvalid(field);
        }
        return clean;
    }

    /** Namen der geänderten Werte fürs Protokoll, nie die Texte selbst. */
    static List<String> changedFields(TemplateRow before, TemplateRow after) {
        List<String> changed = new ArrayList<>();
        compare(changed, "emoji", before.emoji(), after.emoji());
        compare(changed, "active", before.active(), after.active());
        compare(changed, "deNeutral", before.deNeutral(), after.deNeutral());
        compare(changed, "deFemale", before.deFemale(), after.deFemale());
        compare(changed, "deMale", before.deMale(), after.deMale());
        compare(changed, "enNeutral", before.enNeutral(), after.enNeutral());
        compare(changed, "enFemale", before.enFemale(), after.enFemale());
        compare(changed, "enMale", before.enMale(), after.enMale());
        return changed.isEmpty() ? List.of("none") : changed;
    }

    private static void compare(List<String> changed, String name, Object before, Object after) {
        if (!java.util.Objects.equals(before, after)) {
            changed.add(name);
        }
    }

    private String pushFormat(Locale locale) {
        return messages.getMessage("reaction.push", new Object[] { "{0}" }, locale);
    }

    // --- Meldungen

    /**
     * Eine Person aus Sicht der Administration: Nummer ({@code null}, wenn ihr Konto gelöscht ist, #122), Ausschluss und
     * offene Meldungen über sie.
     */
    public record SubjectDto(Integer number, boolean excluded, Instant excludedUntil, long openReports) {}

    /**
     * Eine Meldung: Anlass, Herkunft ({@code member} oder {@code auto}), meldende Person als Nummer ({@code null} bei
     * automatischer Erkennung oder gelöschtem Konto), gemeldete Person als {@link SubjectDto}; bei {@code auto} Zahl,
     * Grenze und Tage der Auffälligkeit; {@code closure} {@code account_deleted}, wenn die Kontolöschung der gemeldeten
     * Person die Meldung geschlossen hat (dann ohne Ergebnis). Nie ein Verlauf, nie ein Name.
     */
    public record ReportDto(
        UUID id,
        String reason,
        String source,
        Integer reporter,
        SubjectDto reported,
        String note,
        boolean ended,
        String status,
        String result,
        String closure,
        Integer count,
        Integer limit,
        Integer days,
        Instant createdAt,
        Instant resolvedAt
    ) {}

    /** {@code open}: offene Meldungen (älteste zuerst) und die Zahl; {@code done}: zuletzt geschlossene. */
    public record ReportsDto(List<ReportDto> open, List<ReportDto> done, long openCount) {}

    @Transactional
    public ReportsDto reports() {
        List<AdminReportRow> open = reports.list(RivalReportStore.OPEN, LIST_LIMIT);
        List<AdminReportRow> done = reports.list(RivalReportStore.DONE, 50);
        Set<UUID> persons = new LinkedHashSet<>();
        for (AdminReportRow row : open) {
            persons.add(row.reportedId());
            persons.add(row.reporterId());
        }
        for (AdminReportRow row : done) {
            persons.add(row.reportedId());
            persons.add(row.reporterId());
        }
        persons.remove(null);
        Map<UUID, Integer> numbers = subjects.numbers(persons);
        Map<UUID, Long> openCounts = reports.openCounts(persons);
        Instant now = clock.instant();
        return new ReportsDto(
            open.stream().map(row -> dto(row, numbers, openCounts, now)).toList(),
            done.stream().map(row -> dto(row, numbers, openCounts, now)).toList(),
            reports.countOpen()
        );
    }

    @Transactional
    public ReportDto report(UUID id) {
        AdminReportRow row = reports.find(id).orElseThrow(NotFoundException::new);
        Set<UUID> persons = new HashSet<>();
        if (row.reportedId() != null) {
            persons.add(row.reportedId());
        }
        if (row.reporterId() != null) {
            persons.add(row.reporterId());
        }
        return dto(row, subjects.numbers(persons), reports.openCounts(persons), clock.instant());
    }

    private ReportDto dto(AdminReportRow row, Map<UUID, Integer> numbers, Map<UUID, Long> openCounts, Instant now) {
        // Nach der Kontolöschung der gemeldeten Person ohne Nummer und ohne Profil (#122)
        RivalProfile profile = row.reportedId() == null ? null : profiles.findByIdAndOwnerId(row.reportedId(), row.reportedId()).orElse(null);
        boolean excluded = profile != null && profile.isExcluded(now);
        SubjectDto reported = new SubjectDto(
            row.reportedId() == null ? null : numbers.get(row.reportedId()),
            excluded,
            excluded ? profile.getExcludedUntil() : null,
            row.reportedId() == null ? 0L : openCounts.getOrDefault(row.reportedId(), 0L)
        );
        return new ReportDto(
            row.id(),
            row.reason(),
            row.source(),
            row.reporterId() == null ? null : numbers.get(row.reporterId()),
            reported,
            row.note(),
            row.ended(),
            row.status(),
            row.result(),
            row.closure(),
            row.autoCount(),
            row.autoLimit(),
            row.autoDays(),
            row.createdAt(),
            row.resolvedAt()
        );
    }

    /** Schließt eine offene Meldung mit Ergebnis (Pflicht, höchstens 500 Zeichen). */
    @Transactional
    public ReportDto close(UUID actorId, UUID id, String result) {
        reports.find(id).orElseThrow(NotFoundException::new);
        String text = reason(result, "result");
        if (!reports.close(id, text, clock.instant())) {
            throw RivalErrors.reportClosed();
        }
        audit.record(actorId, "rival.report.close", REPORT_TARGET, id, null);
        LOG.info("Meldung im Kontrahenten-Modus geschlossen");
        return report(id);
    }

    /**
     * Schließt die gemeldete Person aus (befristet bis {@code until} oder dauerhaft) und die Meldung mit dem Grund als
     * Ergebnis.
     */
    @Transactional
    public ReportDto excludeReported(UUID actorId, UUID reportId, String reason, Instant until) {
        AdminReportRow row = reports.find(reportId).orElseThrow(NotFoundException::new);
        if (!RivalReportStore.OPEN.equals(row.status())) {
            throw RivalErrors.reportClosed();
        }
        String text = reason(reason, "reason");
        exclude(actorId, row.reportedId(), text, until);
        reports.close(reportId, text, clock.instant());
        audit.record(actorId, "rival.report.close", REPORT_TARGET, reportId, "excluded");
        return report(reportId);
    }

    // --- Ausschlüsse

    /** Ein wirksamer Ausschluss: Person als Nummer, seit, bis ({@code null} = dauerhaft), Grund. */
    public record ExclusionDto(int number, Instant excludedAt, Instant until, String reason) {}

    @Transactional
    public List<ExclusionDto> exclusions() {
        List<ExclusionRow> rows = store.exclusions(clock.instant(), LIST_LIMIT);
        Map<UUID, Integer> numbers = subjects.numbers(rows.stream().map(ExclusionRow::personId).toList());
        return rows.stream().map(row -> new ExclusionDto(numbers.get(row.personId()), row.excludedAt(), row.until(), row.reason())).toList();
    }

    /** Schließt eine Person über ihre Nummer aus; unbekannt oder ohne Kontrahentenprofil 404. */
    @Transactional
    public ExclusionDto excludeNumber(UUID actorId, int number, String reason, Instant until) {
        UUID person = subjects.person(number).orElseThrow(NotFoundException::new);
        RivalProfile profile = exclude(actorId, person, reason(reason, "reason"), until);
        return new ExclusionDto(number, profile.getExcludedAt(), profile.getExcludedUntil(), profile.getExcludedReason());
    }

    /** Hebt einen Ausschluss auf; der Modus bleibt aus, bis die Person ihn wieder einschaltet. */
    @Transactional
    public void lift(UUID actorId, int number) {
        UUID person = subjects.person(number).orElseThrow(NotFoundException::new);
        RivalProfile profile = profiles.findByIdAndOwnerId(person, person).orElseThrow(NotFoundException::new);
        if (profile.getExcludedAt() == null) {
            return;
        }
        profile.liftExclusion();
        RivalProfile saved = profiles.saveAndFlush(profile);
        changes.record(person, RivalProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        audit.record(actorId, "rival.exclusion.lift", SUBJECT_TARGET, null, "number=" + number);
        LOG.info("Ausschluss vom Kontrahenten-Modus aufgehoben");
    }

    /**
     * Ausschluss setzen: Modus aus (Kontrahenten sehen nur „pausiert“), keine neuen Mitteilungen oder Reaktionen,
     * Einschalten 403 {@code rival-excluded}. Verbindungen und Verlauf bleiben, damit ein befristeter Ausschluss nach
     * Ablauf ohne neue Verbindungen endet und der Ausschluss nicht öffentlich wird.
     */
    private RivalProfile exclude(UUID actorId, UUID person, String reason, Instant until) {
        Instant now = clock.instant();
        if (until != null && !until.isAfter(now)) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
        }
        RivalProfile profile = profiles.findByIdAndOwnerId(person, person).orElseThrow(NotFoundException::new);
        profile.exclude(now, until, reason);
        // Ein älteres „einschalten“ aus der Warteschlange gewinnt nicht gegen den Ausschluss (es würde ohnehin abgelehnt)
        profile.changeFieldClock(FieldClocks.parse(profile.getFieldClock()).with("active", now).format());
        RivalProfile saved = profiles.saveAndFlush(profile);
        changes.record(person, RivalProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        int number = subjects.number(person);
        audit.record(actorId, "rival.exclude", SUBJECT_TARGET, null, "number=" + number + ",until=" + (until == null ? "permanent" : until.toString()));
        LOG.info("Person vom Kontrahenten-Modus ausgeschlossen ({})", until == null ? "dauerhaft" : "befristet");
        return saved;
    }

    private static String reason(String value, String field) {
        String clean = value == null ? "" : value.strip();
        if (clean.isEmpty() || clean.length() > MAX_REASON) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation") {
                @Override
                public Map<String, Object> getProperties() {
                    return Map.of("field", field);
                }
            };
        }
        return clean;
    }
}
