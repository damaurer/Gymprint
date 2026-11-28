package app.gymprint.rival.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.exercise.service.ExerciseService.ExerciseNames;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalConnectionStore.ContactRow;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalEventStore.ActivityRow;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalEventStore.HistoryRow;
import app.gymprint.rival.repository.RivalEventStore.RecordRow;
import app.gymprint.rival.repository.RivalEventStore.WeekCount;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReactionStore.ReactionRow;
import app.gymprint.rival.repository.RivalReportStore;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Function;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Übersicht des Kontrahenten-Modus (#120, FA-RIVAL-16 bis -18, -20, -22, -25, docs/02 §3.8a, ADR 0093): Kontrahenten mit
 * Zustand, Verlauf der letzten 90 Tage, Stummschalten, Beenden, Blockieren und Melden.
 *
 * <ul>
 *   <li>Gelesen wird nur über {@link RivalAccessPolicy}: eine Person im Verlauf ist lesbar, solange eine bestätigte
 *       Verbindung besteht ({@code canRead}); die Abfragen filtern zusätzlich in SQL vor.
 *   <li>Beenden und Blockieren löschen den gemeinsamen Verlauf auf beiden Seiten (Zustellungen und Reaktionen zwischen
 *       beiden), Mitteilungen bleiben für andere Kontrahenten. Die andere Seite erfährt nichts außer über ihre Geräte, die
 *       den Spiegel ({@code rival-mute}, {@code rival-reaction}) abgleichen.
 *   <li>Stummschalten geht über die Warteschlange ({@link RivalMuteSyncHandler}); die andere Seite erfährt nichts.
 * </ul>
 */
@Service
public class RivalContactService {

    public static final String MUTE_ENTITY = "rival-mute";

    /** Höchstens so viele Einträge je Seite des Verlaufs. */
    static final int PAGE_LIMIT = 100;
    /** Für „ungelesen“ genügen die jüngsten Zeitpunkte; der Zähler zeigt darüber „99+“. */
    static final int UNREAD_LIMIT = 100;
    /** Meldungen je Person und Tag. */
    static final int REPORTS_PER_DAY = 10;

    private static final Logger LOG = LoggerFactory.getLogger(RivalContactService.class);

    private final RivalAccessPolicy access;
    private final RivalConnectionStore connections;
    private final RivalEventStore events;
    private final RivalReactionStore reactions;
    private final RivalReportStore reports;
    private final RivalReactionOptions options;
    private final RivalTexts texts;
    private final RivalProperties properties;
    private final UserProfileService accounts;
    private final UserSettingsService settings;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final MeterRegistry meters;

    private final RivalSettingsService rivalSettings;

    RivalContactService(
        RivalAccessPolicy access,
        RivalConnectionStore connections,
        RivalEventStore events,
        RivalReactionStore reactions,
        RivalReportStore reports,
        RivalReactionOptions options,
        RivalTexts texts,
        RivalProperties properties,
        UserProfileService accounts,
        UserSettingsService settings,
        SyncChangeRecorder changes,
        Clock clock,
        MeterRegistry meters,
        RivalSettingsService rivalSettings
    ) {
        this.rivalSettings = rivalSettings;
        this.access = access;
        this.connections = connections;
        this.events = events;
        this.reactions = reactions;
        this.reports = reports;
        this.options = options;
        this.texts = texts;
        this.properties = properties;
        this.accounts = accounts;
        this.settings = settings;
        this.changes = changes;
        this.clock = clock;
        this.meters = meters;
    }

    /**
     * Ein Kontrahent aus Sicht der Person. {@code lastStartedAt} leitet im Client „in der letzten Stunde gestartet“ und
     * „heute trainiert“ ab (ein „trainiert gerade“ gibt es nicht, FA-RIVAL-10); {@code paused}, wenn sein Modus nicht
     * wirkt (FA-RIVAL-20); {@code muted} ist die eigene Stummschaltung.
     */
    public record ContactDto(
        UUID id,
        String name,
        String firstName,
        Instant connectedAt,
        Instant lastActivityAt,
        Instant lastStartedAt,
        String lastStartedPlan,
        boolean paused,
        boolean muted
    ) {}

    /**
     * Antwort von {@code GET /api/rivals/contacts}: Kontrahenten nach letzter Aktivität, Höchstzahl und die Zeitpunkte
     * der jüngsten eingegangenen Mitteilungen und Reaktionen, aus denen der Client mit dem Lesestand „ungelesen“ zählt.
     */
    public record ContactsDto(String status, int max, List<ContactDto> rivals, List<Instant> incoming) {}

    /** Eine Reaktion unter einer Mitteilung („Du: Viel Erfolg!“, „Sam: Respekt!“). */
    public record ReactionLineDto(UUID id, UUID personId, String name, String emoji, String text, boolean own) {}

    /**
     * Ein Eintrag des Verlaufs. Fremde Mitteilungen tragen die Auswahl der Reaktionen ({@code options}, fertige Texte für
     * ihren Absender) und die eigene Wahl ({@code chosen}), damit das Reaktionsblatt offline aus dem Spiegel arbeitet;
     * eigene Mitteilungen ({@code own}) die Reaktionen der Kontrahenten.
     */
    public record HistoryEntryDto(
        UUID id,
        String kind,
        boolean own,
        UUID senderId,
        String sender,
        String text,
        Instant occurredAt,
        boolean late,
        List<ReactionLineDto> reactions,
        List<RivalReactionOptions.OptionDto> options,
        UUID chosen
    ) {}

    /** Eine Seite des Verlaufs; {@code next} ist der Cursor der nächsten, leer am Ende. */
    public record HistoryDto(List<HistoryEntryDto> entries, String next) {}

    /** Wochenvergleich (FA-RIVAL-25): geteilte Starts und Bestleistungen dieser Woche, ohne weitere Werte. */
    public record WeekDto(int mineWorkouts, int mineRecords, int theirWorkouts, int theirRecords) {}

    /** {@code GET /api/rivals/contacts/{id}}: Kontrahent und Wochenvergleich. */
    public record DetailDto(ContactDto rival, WeekDto week) {}

    /** Eine von der Person blockierte Person (Einstellungen → Blockierte Personen). */
    public record BlockedDto(UUID id, String name, Instant blockedAt) {}

    @Transactional(readOnly = true)
    public ContactsDto contacts(UUID viewer) {
        access.requireConsent(viewer);
        Instant since = clock.instant().minus(properties.events().retention());
        Map<UUID, ActivityRow> activity = events.activity(viewer, since);
        List<ContactDto> result = new ArrayList<>();
        for (ContactRow row : connections.contacts(viewer)) {
            if (access.canRead(viewer, row.other())) {
                result.add(contact(row, activity.get(row.other())));
            }
        }
        result.sort(Comparator.comparing(ContactDto::lastActivityAt).reversed().thenComparing(ContactDto::name, Comparator.nullsLast(Comparator.naturalOrder())));
        List<Instant> incoming = new ArrayList<>(events.incomingTimes(viewer, since, UNREAD_LIMIT));
        incoming.addAll(reactions.receivedTimes(viewer, since, UNREAD_LIMIT));
        incoming.sort(Comparator.reverseOrder());
        return new ContactsDto(access.status(viewer).wire(), rivalSettings.maxRivals(), result, List.copyOf(incoming.subList(0, Math.min(UNREAD_LIMIT, incoming.size()))));
    }

    @Transactional(readOnly = true)
    public DetailDto detail(UUID viewer, UUID rival) {
        access.requireConsent(viewer);
        access.requireReadable(viewer, rival);
        ContactRow row = connections.contact(viewer, rival).orElseThrow(NotFoundException::new);
        Instant now = clock.instant();
        ActivityRow activity = events.activity(viewer, now.minus(properties.events().retention())).get(rival);
        ZoneId zone = zone(viewer);
        Instant weekStart = now.atZone(zone).toLocalDate().with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY)).atStartOfDay(zone).toInstant();
        WeekCount mine = events.weekCount(viewer, rival, weekStart);
        WeekCount theirs = events.weekCount(rival, viewer, weekStart);
        return new DetailDto(contact(row, activity), new WeekDto(mine.workouts(), mine.records(), theirs.workouts(), theirs.records()));
    }

    private ContactDto contact(ContactRow row, ActivityRow activity) {
        String name = accounts.get(row.other()).getDisplayName();
        Instant last = activity == null || activity.lastAt().isBefore(row.connectedAt()) ? row.connectedAt() : activity.lastAt();
        return new ContactDto(
            row.other(),
            name,
            firstName(name),
            row.connectedAt(),
            last,
            activity == null ? null : activity.lastStartedAt(),
            activity == null ? null : texts.planName(activity.lastStartedData()),
            !access.isActive(row.other()),
            row.muted()
        );
    }

    static String firstName(String name) {
        if (name == null || name.isBlank()) {
            return null;
        }
        return name.strip().split("\\s+")[0];
    }

    /**
     * Verlauf der letzten 90 Tage, neueste zuerst; mit {@code rival} nur mit dieser Person (sonst 404, wenn nicht lesbar).
     * Texte fertig in der Sprache der Oberfläche und der Gewichtseinheit der Person.
     */
    @Transactional(readOnly = true)
    public HistoryDto history(UUID viewer, String language, UUID rival, String cursor, int limit) {
        access.requireConsent(viewer);
        if (rival != null) {
            access.requireReadable(viewer, rival);
            if (rival.equals(viewer)) {
                throw new NotFoundException();
            }
        }
        int size = Math.max(1, Math.min(PAGE_LIMIT, limit));
        Instant beforeAt = null;
        UUID beforeId = null;
        if (cursor != null && !cursor.isBlank()) {
            int split = cursor.lastIndexOf('_');
            try {
                beforeAt = Instant.parse(cursor.substring(0, split));
                beforeId = UUID.fromString(cursor.substring(split + 1));
            } catch (IndexOutOfBoundsException | DateTimeParseException | IllegalArgumentException e) {
                throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
            }
        }
        Instant since = clock.instant().minus(properties.events().retention());
        List<HistoryRow> rows = events.history(viewer, rival, since, beforeAt, beforeId, size + 1);
        boolean more = rows.size() > size;
        List<HistoryRow> page = more ? rows.subList(0, size) : rows;

        Locale locale = Locale.forLanguageTag("en".equals(language) ? "en" : "de");
        String lang = locale.getLanguage();
        RivalTexts.Recipient recipient = new RivalTexts.Recipient(false, settings.weightUnit(viewer), accounts.timeZone(viewer));
        Map<UUID, Boolean> readable = new HashMap<>();
        Map<UUID, String> names = new HashMap<>();
        Function<UUID, String> name = person -> names.computeIfAbsent(person, id -> texts.sender(accounts.get(id).getDisplayName(), locale));
        Map<String, List<RivalReactionOptions.OptionDto>> optionCache = new HashMap<>();

        List<UUID> ownIds = page.stream().filter(HistoryRow::own).map(row -> row.event().id()).toList();
        Map<UUID, List<ReactionRow>> received = new LinkedHashMap<>();
        for (ReactionRow reaction : reactions.onEvents(ownIds)) {
            if (rival != null && !reaction.ownerId().equals(rival)) {
                continue;
            }
            if (readable.computeIfAbsent(reaction.ownerId(), person -> access.canRead(viewer, person))) {
                received.computeIfAbsent(reaction.eventId(), id -> new ArrayList<>()).add(reaction);
            }
        }

        List<HistoryEntryDto> entries = new ArrayList<>();
        for (HistoryRow row : page) {
            EventRow event = row.event();
            List<RecordRow> records = RivalEventStore.RECORD.equals(event.kind()) ? events.records(event.id()) : List.of();
            Map<UUID, ExerciseNames> exerciseNames = texts.names(records);
            if (row.own()) {
                List<ReactionLineDto> lines = received
                    .getOrDefault(event.id(), List.of())
                    .stream()
                    .map(r -> new ReactionLineDto(r.id(), r.ownerId(), name.apply(r.ownerId()), r.emoji(), r.text(lang), false))
                    .toList();
                entries.add(
                    new HistoryEntryDto(event.id(), event.kind(), true, viewer, null, texts.ownBody(event, records, exerciseNames, recipient, locale), event.occurredAt(), event.late(), lines, List.of(), null)
                );
                continue;
            }
            if (!readable.computeIfAbsent(event.ownerId(), person -> access.canRead(viewer, person))) {
                continue;
            }
            Optional<ReactionRow> own = reactions.find(event.id(), viewer);
            // Die eigene Reaktion in der Sprache, in der sie beim Absender ankam (genau der Vorschautext, FR-35)
            String senderLanguage = options.language(event.ownerId());
            List<ReactionLineDto> lines = own
                .map(r -> List.of(new ReactionLineDto(r.id(), viewer, null, r.emoji(), r.text(senderLanguage), true)))
                .orElse(List.of());
            List<RivalReactionOptions.OptionDto> choices = optionCache.computeIfAbsent(event.ownerId() + "/" + event.kind(), key -> options.forEvent(event, Integer.MAX_VALUE));
            entries.add(
                new HistoryEntryDto(
                    event.id(),
                    event.kind(),
                    false,
                    event.ownerId(),
                    name.apply(event.ownerId()),
                    texts.body(event, records, exerciseNames, recipient, locale),
                    event.occurredAt(),
                    event.late(),
                    lines,
                    choices,
                    own.map(ReactionRow::templateId).orElse(null)
                )
            );
        }
        String next = null;
        if (more) {
            EventRow last = page.getLast().event();
            next = last.occurredAt() + "_" + last.id();
        }
        return new HistoryDto(entries, next);
    }

    // --- Stummschalten (Warteschlange)

    /** Stand für die Synchronisation: die eigene Stummschaltung je Kontrahent (ID = andere Person). */
    static Map<String, Object> muteState(ContactRow row) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", row.other());
        state.put("version", row.updatedAt().toEpochMilli());
        state.put("muted", row.muted());
        return state;
    }

    @Transactional(readOnly = true)
    public Optional<Map<String, Object>> muteState(UUID viewer, UUID rival) {
        return connections.contact(viewer, rival).map(RivalContactService::muteState);
    }

    @Transactional(readOnly = true)
    public List<Map<String, Object>> muteStates(UUID viewer) {
        return connections.contacts(viewer).stream().map(RivalContactService::muteState).toList();
    }

    /** Besteht eine bestätigte Verbindung, die die Person lesen darf? Wirft nie. */
    @Transactional(readOnly = true)
    public boolean connected(UUID viewer, UUID rival) {
        return access.canRead(viewer, rival) && !viewer.equals(rival);
    }

    /** Stummschalten (FA-RIVAL-17): nur die eigenen Benachrichtigungen; die andere Seite erfährt nichts. */
    @Transactional
    public Map<String, Object> mute(UUID viewer, UUID rival, boolean muted) {
        access.requireConsent(viewer);
        access.requireReadable(viewer, rival);
        Instant version = connections.setMuted(viewer, rival, muted, clock.instant()).orElseThrow(NotFoundException::new);
        changes.record(viewer, MUTE_ENTITY, rival, SyncChangeKind.UPDATED, version.toEpochMilli());
        return muteState(connections.contact(viewer, rival).orElseThrow(NotFoundException::new));
    }

    // --- Beenden, Blockieren, Freigeben

    /** Verbindung beenden (FA-RIVAL-18): ohne Nachricht an die andere Seite, gemeinsamer Verlauf bei beiden weg. */
    @Transactional
    public void end(UUID viewer, UUID rival) {
        access.requireConsent(viewer);
        access.requireReadable(viewer, rival);
        // Zuerst sperren: gleichzeitige Zustellungen und Reaktionen warten und finden danach keine Verbindung mehr
        if (!connections.lockConfirmed(viewer, rival)) {
            throw new NotFoundException();
        }
        eraseBetween(viewer, rival);
        if (!connections.deleteConfirmed(viewer, rival)) {
            throw new NotFoundException();
        }
        meters.counter("gymprint.rival.connections.ended", "how", "ended").increment();
        LOG.info("Kontrahenten-Verbindung beendet");
    }

    /**
     * Blockieren: beendet die Verbindung und hält eine Sperre ohne Verlauf; ein erneutes Verbinden ergibt für beide nur
     * „nicht möglich“, bis die blockierende Person freigibt.
     */
    @Transactional
    public void block(UUID viewer, UUID rival) {
        access.requireConsent(viewer);
        access.requireReadable(viewer, rival);
        // Zuerst sperren: gleichzeitige Zustellungen und Reaktionen warten und finden danach keine Verbindung mehr
        if (!connections.lockConfirmed(viewer, rival)) {
            throw new NotFoundException();
        }
        eraseBetween(viewer, rival);
        if (!connections.block(viewer, rival, clock.instant())) {
            throw new NotFoundException();
        }
        meters.counter("gymprint.rival.connections.ended", "how", "blocked").increment();
        LOG.info("Kontrahent blockiert");
    }

    /** Sperre aufheben; nur eigene Sperren, sonst 404. Danach geht Verbinden wieder nur persönlich. */
    @Transactional
    public void unblock(UUID viewer, UUID blocked) {
        access.requireConsent(viewer);
        if (!connections.unblock(viewer, blocked)) {
            throw new NotFoundException();
        }
    }

    @Transactional(readOnly = true)
    public List<BlockedDto> blocked(UUID viewer) {
        access.requireConsent(viewer);
        Locale locale = Locale.forLanguageTag("de");
        return connections
            .listBlockedBy(viewer)
            .stream()
            .map(row -> new BlockedDto(row.other(), texts.sender(accounts.get(row.other()).getDisplayName(), locale), row.blockedAt()))
            .toList();
    }

    /**
     * Gemeinsamer Verlauf beider: Reaktionen in beide Richtungen (die Spiegel der Reagierenden erfahren es),
     * Zustellungen in beide Richtungen und die Stummschaltung beider Seiten (Spiegel {@code rival-mute}). Läuft vor dem
     * Löschen der Verbindung. Auch von Widerruf und Kontolöschung je Kontrahent genutzt.
     */
    void eraseBetween(UUID first, UUID second) {
        for (ReactionRow reaction : reactions.between(first, second)) {
            changes.record(reaction.ownerId(), RivalReactionService.ENTITY, reaction.eventId(), SyncChangeKind.DELETED, reaction.version() + 1);
            reactions.delete(reaction.id());
        }
        events.deleteDeliveriesBetween(first, second);
        long version = clock.instant().toEpochMilli();
        connections
            .find(first, second)
            .ifPresent(row -> {
                changes.record(first, MUTE_ENTITY, second, SyncChangeKind.DELETED, version);
                changes.record(second, MUTE_ENTITY, first, SyncChangeKind.DELETED, version);
            });
    }

    // --- Melden

    /**
     * Meldung an die Administration (FA-RIVAL-22): die gemeldete Person erfährt nie, wer gemeldet hat. Möglich für
     * verbundene und selbst blockierte Personen; mit {@code end} endet eine bestehende Verbindung danach.
     */
    @Transactional
    public void report(UUID viewer, UUID reported, String reason, String note, boolean end) {
        access.requireConsent(viewer);
        if (!RivalReportStore.REASONS.contains(reason)) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
        }
        boolean connected = connected(viewer, reported);
        boolean blockedByMe = connections.find(viewer, reported).filter(row -> RivalConnectionStore.BLOCKED.equals(row.status()) && viewer.equals(row.blockedBy())).isPresent();
        if (!connected && !blockedByMe) {
            throw new NotFoundException();
        }
        Instant now = clock.instant();
        if (reports.countSince(viewer, now.minus(Duration.ofDays(1))) >= REPORTS_PER_DAY) {
            throw RivalErrors.reportLimit();
        }
        String text = note == null || note.isBlank() ? null : note.strip();
        reports.insert(UUID.randomUUID(), viewer, reported, reason, text, end && connected, now);
        meters.counter("gymprint.rival.reports", "reason", reason).increment();
        LOG.info("Meldung im Kontrahenten-Modus eingegangen");
        if (end && connected) {
            end(viewer, reported);
        }
    }

    private ZoneId zone(UUID person) {
        ZoneId zone = accounts.timeZone(person);
        return zone == null ? RivalTexts.DEFAULT_ZONE : zone;
    }
}
