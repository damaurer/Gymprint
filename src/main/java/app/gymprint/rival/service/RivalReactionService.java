package app.gymprint.rival.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalEventStore.DeliveryStatus;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReactionStore.ReactionRow;
import app.gymprint.rival.repository.RivalReactionStore.TemplateRow;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Reaktionen auf Mitteilungen (#119, FA-RIVAL-12 bis -15, FR-35, docs/02 §3.8a, ADR 0092).
 *
 * <ul>
 *   <li>Reagieren darf, wer die Mitteilung im eigenen Verlauf hat (eine Zustellung an ihn) und den Absender lesen darf
 *       ({@link RivalAccessPolicy#canRead}); sonst 404. Auf Reaktionen gibt es keine Reaktion, weil Reaktionen keine
 *       Mitteilungen sind.
 *   <li>Die Texte kommen fertig in Sprache und Fassung der Person, an die sich die Reaktion richtet (Absender der
 *       Mitteilung), über {@code ProfileService.textVariant} ({@link RivalReactionOptions}); das Geschlecht steht in keiner Antwort. Gespeichert werden
 *       Fassung und Text als Kopie, damit genau der Vorschautext ankommt.
 *   <li>Höchstens eine Reaktion je Mitteilung und Person: Ändern ersetzt sie, Zurücknehmen löscht sie. Neue und
 *       geänderte zählen gegen die Grenze je Stunde. Der Push geht nach dem Commit über den {@link RivalDispatcher}.
 * </ul>
 *
 * Schreiben geht über REST ({@code PUT}/{@code DELETE}) und die Warteschlange ({@link RivalReactionSyncHandler}); jede
 * Änderung meldet sich als {@code rival-reaction} mit der ID der Mitteilung.
 */
@Service
public class RivalReactionService {

    public static final String ENTITY = "rival-reaction";

    private static final Duration WINDOW = Duration.ofHours(1);
    /** Gesendete Reaktionen bleiben einen Tag gezählt, damit der Nachtlauf auffällig viele erkennt (#121). */
    public static final Duration SEND_RETENTION = Duration.ofDays(1);
    /** Tageszähler der Kennzahlen (#121). */
    public static final String REACTIONS_COUNTER = "rival.reactions";

    private final RivalReactionStore reactions;
    private final RivalEventStore events;
    private final RivalAccessPolicy access;
    private final RivalDispatcher dispatcher;
    private final RivalProperties properties;
    private final RivalReactionOptions options;
    private final UserSettingsService settings;
    private final UserProfileService accounts;
    private final RivalTexts texts;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final RivalConnectionStore connections;
    private final RivalCounters counters;

    RivalReactionService(
        RivalReactionStore reactions,
        RivalEventStore events,
        RivalAccessPolicy access,
        RivalDispatcher dispatcher,
        RivalProperties properties,
        RivalReactionOptions options,
        UserSettingsService settings,
        UserProfileService accounts,
        RivalTexts texts,
        SyncChangeRecorder changes,
        Clock clock,
        RivalConnectionStore connections,
        RivalCounters counters
    ) {
        this.connections = connections;
        this.counters = counters;
        this.reactions = reactions;
        this.events = events;
        this.access = access;
        this.dispatcher = dispatcher;
        this.properties = properties;
        this.options = options;
        this.settings = settings;
        this.accounts = accounts;
        this.texts = texts;
        this.changes = changes;
        this.clock = clock;
    }

    /**
     * Antwort von {@code GET /api/rivals/events/{id}/reaction-options}: an wen die Reaktion geht (Name), die Mitteilung
     * als Text in der Sprache der Oberfläche und die Vorlagen des Anlasses; {@code chosen} ist die eigene Reaktion.
     */
    public record OptionsDto(UUID eventId, String recipient, String kind, String event, Instant occurredAt, List<RivalReactionOptions.OptionDto> options, UUID chosen) {}

    /** Die eigene Reaktion, wie REST und Warteschlange sie zurückgeben. */
    public record ReactionDto(UUID eventId, UUID templateId, String emoji, String textDe, String textEn, Instant reactedAt, long version) {}

    @Transactional(readOnly = true)
    public OptionsDto options(UUID viewer, UUID eventId, String language) {
        access.requireConsent(viewer);
        EventRow event = readable(viewer, eventId);
        String lang = "en".equals(language) ? "en" : "de";
        Locale locale = Locale.forLanguageTag(lang);
        RivalTexts.Recipient recipient = new RivalTexts.Recipient(false, settings.weightUnit(viewer), accounts.timeZone(viewer));
        List<RivalEventStore.RecordRow> records = RivalEventStore.RECORD.equals(event.kind()) ? events.records(eventId) : List.of();
        String text = texts.body(event, records, texts.names(records), recipient, locale);
        UUID chosen = reactions.find(eventId, viewer).map(ReactionRow::templateId).orElse(null);
        return new OptionsDto(
            eventId,
            texts.sender(accounts.get(event.ownerId()).getDisplayName(), locale),
            event.kind(),
            text,
            event.occurredAt(),
            options.forEvent(event, Integer.MAX_VALUE),
            chosen
        );
    }

    /** Setzt oder ändert die eigene Reaktion; der Push folgt nach dem Commit. */
    @Transactional
    public ReactionDto react(UUID viewer, UUID eventId, UUID templateId) {
        access.requireActive(viewer);
        EventRow event = readable(viewer, eventId);
        // Verbindung bis zum Commit halten: ein gleichzeitiges Beenden wartet und löscht danach auch diese Reaktion
        if (!connections.connectedShared(viewer, event.ownerId())) {
            throw new NotFoundException();
        }
        TemplateRow template = reactions.template(templateId).filter(TemplateRow::active).filter(t -> t.occasion().equals(event.kind())).orElseThrow(RivalErrors::reactionTemplate);
        Optional<ReactionRow> existing = reactions.lock(eventId, viewer);
        String variant = options.variant(event.ownerId());
        if (existing.isPresent() && existing.get().templateId().equals(templateId)) {
            // Dieselbe Reaktion noch einmal (z. B. aus Benachrichtigung und App): nichts Neues, kein zweiter Push
            return dto(existing.get());
        }
        Instant now = clock.instant();
        checkLimit(viewer, now);
        ReactionRow saved = reactions.upsert(eventId, viewer, template, variant, dispatcher.reactionStatus(event, viewer, now), now);
        reactions.recordSend(viewer, now, now.minus(SEND_RETENTION));
        counters.count(REACTIONS_COUNTER, now);
        changes.record(viewer, ENTITY, eventId, existing.isPresent() ? SyncChangeKind.UPDATED : SyncChangeKind.CREATED, saved.version());
        if (saved.status() == DeliveryStatus.PENDING) {
            RivalEventService.afterCommit(() -> dispatcher.sendReactionNow(saved.id()));
        } else {
            dispatcher.countReaction(saved.status());
        }
        return dto(saved);
    }

    /**
     * Nimmt die eigene Reaktion zurück; ohne Reaktion ohne Wirkung. Die Mitteilung muss weiter lesbar sein, damit niemand
     * über das Zurücknehmen erfährt, ob es eine Mitteilung gibt.
     */
    @Transactional
    public void withdraw(UUID viewer, UUID eventId) {
        access.requireConsent(viewer);
        readable(viewer, eventId);
        reactions
            .lock(eventId, viewer)
            .ifPresent(reaction -> {
                reactions.delete(reaction.id());
                changes.record(viewer, ENTITY, eventId, SyncChangeKind.DELETED, reaction.version() + 1);
            });
    }

    /** Eigene Reaktion für die Warteschlange; leer ohne. */
    @Transactional(readOnly = true)
    public Optional<ReactionDto> own(UUID viewer, UUID eventId) {
        return reactions.find(eventId, viewer).map(RivalReactionService::dto);
    }

    @Transactional(readOnly = true)
    public List<ReactionDto> own(UUID viewer) {
        return reactions.own(viewer).stream().map(RivalReactionService::dto).toList();
    }

    /**
     * Vor dem Löschen eigener Mitteilungen (Widerruf, Kontolöschung): Reaktionen darauf verschwinden mit ihnen, die
     * Spiegel der Reagierenden erfahren es; danach die eigenen Reaktionen samt Zählern.
     */
    void eraseFor(UUID person, boolean notifyOwnMirror) {
        for (ReactionRow reaction : reactions.onEventsOf(person)) {
            if (!reaction.ownerId().equals(person)) {
                changes.record(reaction.ownerId(), ENTITY, reaction.eventId(), SyncChangeKind.DELETED, reaction.version() + 1);
            }
        }
        // Bei der Kontolöschung gibt es keinen eigenen Spiegel mehr (und keine Änderungsfolge der Person)
        for (ReactionRow reaction : notifyOwnMirror ? reactions.own(person) : List.<ReactionRow>of()) {
            changes.record(person, ENTITY, reaction.eventId(), SyncChangeKind.DELETED, reaction.version() + 1);
        }
        reactions.deleteAll(person);
    }

    static ReactionDto dto(ReactionRow row) {
        return new ReactionDto(row.eventId(), row.templateId(), row.emoji(), row.textDe(), row.textEn(), row.reactedAt(), row.version());
    }

    /** Stand für die Synchronisation (Feldnamen wie im Client); ohne Fassung, damit das Geschlecht nie erscheint. */
    static Map<String, Object> state(ReactionDto reaction) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", reaction.eventId());
        state.put("version", reaction.version());
        state.put("eventId", reaction.eventId());
        state.put("templateId", reaction.templateId());
        state.put("emoji", reaction.emoji());
        state.put("textDe", reaction.textDe());
        state.put("textEn", reaction.textEn());
        state.put("reactedAt", reaction.reactedAt().toString());
        return state;
    }

    /** Hat die Person die Mitteilung im Verlauf und darf ihren Absender lesen? Wirft nie. */
    @Transactional(readOnly = true)
    public boolean reactable(UUID viewer, UUID eventId) {
        return visible(viewer, eventId).isPresent();
    }

    private Optional<EventRow> visible(UUID viewer, UUID eventId) {
        return events
            .find(eventId)
            .filter(event -> RivalEventStore.PUBLISHED.equals(event.status()))
            .filter(event -> !event.ownerId().equals(viewer))
            .filter(event -> events.deliveryStatus(eventId, viewer).isPresent())
            .filter(event -> access.canRead(viewer, event.ownerId()));
    }

    private EventRow readable(UUID viewer, UUID eventId) {
        return visible(viewer, eventId).orElseThrow(NotFoundException::new);
    }

    private void checkLimit(UUID viewer, Instant now) {
        List<Instant> recent = reactions.sendsSince(viewer, now.minus(WINDOW));
        if (recent.size() >= properties.reactions().perHour()) {
            Instant free = recent.get(recent.size() - properties.reactions().perHour()).plus(WINDOW);
            throw RivalErrors.reactionLimit(Duration.between(now, free).toSeconds() + 1);
        }
    }
}
