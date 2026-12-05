package app.gymprint.rival.service;

import app.gymprint.repository.RestoreEventStore;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.exercise.service.ExerciseService.ExerciseNames;
import app.gymprint.notification.service.PushDispatcher;
import app.gymprint.notification.service.PushOccasion;
import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalEventStore.DeliveryRow;
import app.gymprint.rival.repository.RivalEventStore.DeliveryStatus;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalEventStore.RecordRow;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReactionStore.ReactionRow;
import app.gymprint.settings.service.UserSettingsService;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Versand der Mitteilungen (#118, docs/02 §3.8a „Versand“, ADR 0091).
 *
 * <ul>
 *   <li>Je Empfänger mit eingeschaltetem Modus genau eine {@code rival_delivery} beim Veröffentlichen; ihr Zustand
 *       steht damit fest (maßgeblich ist der Zustand beim Entstehen): stumm, nachgemeldet bzw. über der Höchstzahl
 *       („nur Übersicht“), Ruhezeit in der Zeitzone des Empfängers („still“) oder offen. Ausgeschaltete Empfänger
 *       bekommen nichts, auch nichts im Verlauf.
 *   <li>Offene Zustellungen übernimmt ein Lauf mit {@code sending} genau einmal (auch bei zwei Instanzen) und sendet
 *       über den {@link PushDispatcher}; das Ergebnis ist {@code sent} (mindestens ein Gerät), {@code failed} oder ohne
 *       Gerät {@code overview}.
 *   <li>Gesammelte Bestleistungen werden nach dem Sammelfenster veröffentlicht ({@link #publishDue}); ein Start sofort
 *       nach dem Commit ({@link #sendNow}), sonst spätestens beim nächsten Lauf.
 * </ul>
 *
 * Protokoll und Metriken enthalten nur Zahlen und Zustände, nie Namen, Übungen oder Werte (TNFA-05). Metriken:
 * {@code gymprint.rival.deliveries} (Zustand je Zustellung), {@code gymprint.rival.push.latency} (Eingang bis Push,
 * Ziel 95 % unter 10 Sekunden), {@code gymprint.rival.duplicates} (abgewehrte Doppelte).
 */
@Component
public class RivalDispatcher implements DisposableBean {

    private static final Logger LOG = LoggerFactory.getLogger(RivalDispatcher.class);
    private static final int BATCH = 100;

    private final RivalEventStore store;
    private final RivalConnectionStore connections;
    private final RivalProfileRepository profiles;
    private final RivalAccessPolicy access;
    private final RivalProperties properties;
    private final RivalTexts texts;
    private final PushDispatcher push;
    private final UserProfileService accounts;
    private final UserSettingsService settings;
    private final Clock clock;
    private final MeterRegistry meters;
    private final TransactionTemplate transactions;
    private final RivalReactionStore reactions;
    private final RivalReactionOptions reactionOptions;
    /** Sofortversand nach dem Commit, nicht im Thread der Anfrage bzw. der Outbox-Zustellung. */
    private final ExecutorService immediate = Executors.newVirtualThreadPerTaskExecutor();

    private final RivalCounters counters;
    private final RestoreEventStore restores;

    RivalDispatcher(
        RivalEventStore store,
        RivalConnectionStore connections,
        RivalProfileRepository profiles,
        RivalAccessPolicy access,
        RivalProperties properties,
        RivalTexts texts,
        PushDispatcher push,
        UserProfileService accounts,
        UserSettingsService settings,
        Clock clock,
        MeterRegistry meters,
        PlatformTransactionManager transactionManager,
        RivalReactionStore reactions,
        RivalReactionOptions reactionOptions,
        RivalCounters counters,
        RestoreEventStore restores
    ) {
        this.restores = restores;
        this.counters = counters;
        this.reactions = reactions;
        this.reactionOptions = reactionOptions;
        this.store = store;
        this.connections = connections;
        this.profiles = profiles;
        this.access = access;
        this.properties = properties;
        this.texts = texts;
        this.push = push;
        this.accounts = accounts;
        this.settings = settings;
        this.clock = clock;
        this.meters = meters;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        // Rückstau der Mitteilungen (#124): Alter der ältesten offenen Zustellung oder fälligen Sammlung
        io.micrometer.core.instrument.Gauge.builder("gymprint.rival.outbox.oldest", this, RivalDispatcher::oldestBacklogSeconds)
            .description("Alter der ältesten offenen Kontrahenten-Mitteilung")
            .baseUnit("seconds")
            .register(meters);
    }

    private double oldestBacklogSeconds() {
        Instant now = clock.instant();
        return store.oldestBacklog(now).map(oldest -> (double) Math.max(0, Duration.between(oldest, now).toSeconds())).orElse(0d);
    }

    /** Veröffentlicht fällige Sammlungen und sendet alle offenen Zustellungen; für den Lauf und Tests. */
    public void dispatch() {
        publishDue();
        sendPending(null);
        sendPendingReactions(null);
    }

    /** Veröffentlicht Sammlungen, deren Fenster abgelaufen ist; Zahl der veröffentlichten. */
    public int publishDue() {
        int published = 0;
        List<UUID> due;
        do {
            due = transactions.execute(status -> {
                Instant now = clock.instant();
                List<UUID> ids = store.lockDue(now, BATCH);
                ids.forEach(id -> publishRecords(id, now));
                return ids;
            });
            published += due == null ? 0 : due.size();
        } while (due != null && due.size() == BATCH);
        return published;
    }

    /**
     * Veröffentlicht eine Sammlung (in der Transaktion des Aufrufers): Ist der Absender inzwischen aus oder sind alle
     * Bestleistungen zurückgenommen, entfällt sie.
     */
    void publishRecords(UUID id, Instant now) {
        EventRow event = store.find(id).orElse(null);
        if (event == null) {
            return;
        }
        List<RecordRow> records = store.records(id);
        if (records.isEmpty() || !access.isActive(event.ownerId())) {
            store.deleteEvent(id);
            return;
        }
        Instant achieved = records.stream().map(RecordRow::achievedAt).filter(at -> at != null).max(Instant::compareTo).orElse(event.createdAt());
        boolean late = RivalEventRules.late(achieved, now, properties.events().lateRecord());
        boolean withValues = profiles.findByIdAndOwnerId(event.ownerId(), event.ownerId()).map(RivalProfile::isShareValues).orElse(RivalProfile.DEFAULT_SHARE_VALUES);
        store.publish(id, achieved, late, withValues, now);
        counters.count(RivalCounters.EVENTS, now);
        createDeliveries(new EventRow(id, event.ownerId(), event.kind(), event.workoutId(), achieved, event.data(), late, RivalEventStore.PUBLISHED, event.createdAt(), now), now);
    }

    /** Eine Zustellung je Kontrahent mit eingeschaltetem Modus (in der Transaktion des Aufrufers). */
    void createDeliveries(EventRow event, Instant now) {
        for (RivalConnectionStore.ConnectionRow connection : connections.listConnectedShared(event.ownerId())) {
            UUID recipient = connection.other(event.ownerId());
            if (!access.isActive(recipient)) {
                continue;
            }
            DeliveryStatus status = statusFor(event, recipient, now);
            if (store.insertDelivery(event.id(), recipient, status, now)) {
                if (status != DeliveryStatus.PENDING) {
                    count(status);
                }
            } else {
                meters.counter("gymprint.rival.duplicates", "kind", "delivery").increment();
            }
        }
    }

    private DeliveryStatus statusFor(EventRow event, UUID recipient, Instant now) {
        if (connections.muted(recipient, event.ownerId())) {
            return DeliveryStatus.MUTED;
        }
        if (event.late()) {
            return DeliveryStatus.OVERVIEW;
        }
        if (RivalEventStore.RECORD.equals(event.kind()) && store.recordPushes(event.ownerId(), event.workoutId(), recipient) >= properties.events().maxRecordPushes()) {
            return DeliveryStatus.OVERVIEW;
        }
        RivalProfile profile = profiles.findByIdAndOwnerId(recipient, recipient).orElse(null);
        if (profile != null && RivalEventRules.quiet(time(profile.getQuietFrom()), time(profile.getQuietTo()), LocalTime.ofInstant(now, zone(recipient)))) {
            return DeliveryStatus.QUIET;
        }
        return DeliveryStatus.PENDING;
    }

    private ZoneId zone(UUID person) {
        ZoneId zone = accounts.timeZone(person);
        return zone == null ? RivalTexts.DEFAULT_ZONE : zone;
    }

    /**
     * Nach dem Commit eines Starts: dessen Zustellungen sofort senden (TNFA-15), in einem eigenen Thread, damit weder
     * die Übertragung des Geräts noch die Outbox auf die Push-Dienste aller Kontrahenten wartet. Wirft nie.
     */
    public void sendNow(UUID eventId) {
        try {
            immediate.execute(() -> sendNowQuietly(eventId));
        } catch (RuntimeException e) {
            // Beim Herunterfahren abgelehnt: der nächste Lauf holt es nach
            LOG.warn("Mitteilung nicht sofort gesendet: {}", e.getClass().getSimpleName());
        }
    }

    private void sendNowQuietly(UUID eventId) {
        try {
            sendPending(eventId);
        } catch (RuntimeException e) {
            // Der nächste Lauf holt es nach
            LOG.warn("Mitteilung nicht sofort gesendet: {}", e.getClass().getSimpleName());
        }
    }

    @Override
    public void destroy() {
        immediate.shutdown();
    }

    /** Sendet offene Zustellungen (alle oder die einer Mitteilung); wartet, bis jede ein Ergebnis hat. */
    public int sendPending(UUID eventId) {
        transactions.executeWithoutResult(status -> store.failStuck(clock.instant().minus(properties.events().stuckAfter())));
        int sent = 0;
        List<DeliveryRow> claimed;
        do {
            claimed = transactions.execute(status -> store.claimPending(eventId, BATCH, clock.instant()));
            if (claimed == null || claimed.isEmpty()) {
                break;
            }
            List<CompletableFuture<Void>> running = claimed.stream().map(this::send).toList();
            CompletableFuture.allOf(running.toArray(CompletableFuture[]::new)).join();
            sent += claimed.size();
        } while (claimed.size() == BATCH);
        return sent;
    }

    private CompletableFuture<Void> send(DeliveryRow delivery) {
        try {
            EventRow event = store.find(delivery.eventId()).orElse(null);
            if (event == null) {
                return CompletableFuture.completedFuture(null);
            }
            List<RecordRow> records = RivalEventStore.RECORD.equals(event.kind()) ? store.records(event.id()) : List.of();
            Map<UUID, ExerciseNames> names = texts.names(records);
            UUID recipient = delivery.recipientId();
            RivalProfile profile = profiles.findByIdAndOwnerId(recipient, recipient).orElse(null);
            RivalTexts.Recipient target = new RivalTexts.Recipient(profile != null && profile.isHideDetails(), settings.weightUnit(recipient), accounts.timeZone(recipient));
            String sender = accounts.get(event.ownerId()).getDisplayName();
            PushOccasion occasion = RivalEventStore.STARTED.equals(event.kind()) ? PushOccasion.RIVAL_STARTED : PushOccasion.RIVAL_RECORD;
            String topic = topic(event.ownerId());
            Instant received = event.publishedAt() == null ? event.createdAt() : event.publishedAt();
            if (!restores.mayNotify(received)) {
                // Von vor einer Wiederherstellung (#125, TNFA-15): vielleicht schon zugestellt, deshalb nur Verlauf
                finish(delivery, DeliveryStatus.OVERVIEW, event.kind(), null);
                return CompletableFuture.completedFuture(null);
            }
            List<RivalReactionOptions.OptionDto> actions = target.hideDetails() ? List.of() : reactionOptions.forEvent(event, properties.reactions().notificationActions());
            return push
                .send(recipient, null, occasion, topic, locale -> texts.push(event, records, names, sender, target, actions, locale))
                .handle((outcomes, failure) -> {
                    DeliveryStatus status = failure != null ? DeliveryStatus.FAILED : outcome(outcomes);
                    finish(delivery, status, event.kind(), received);
                    return null;
                });
        } catch (RuntimeException e) {
            LOG.warn("Mitteilung nicht gesendet: {}", e.getClass().getSimpleName());
            finish(delivery, DeliveryStatus.FAILED, "unknown", null);
            return CompletableFuture.completedFuture(null);
        }
    }

    private static DeliveryStatus outcome(Map<UUID, PushDispatcher.Outcome> outcomes) {
        if (outcomes.isEmpty()) {
            return DeliveryStatus.OVERVIEW;
        }
        return outcomes.containsValue(PushDispatcher.Outcome.DELIVERED) ? DeliveryStatus.SENT : DeliveryStatus.FAILED;
    }

    private void finish(DeliveryRow delivery, DeliveryStatus status, String kind, Instant received) {
        Instant now = clock.instant();
        try {
            transactions.executeWithoutResult(tx -> store.finish(delivery.id(), status, status == DeliveryStatus.SENT ? now : null));
        } catch (RuntimeException e) {
            LOG.warn("Zustand einer Zustellung nicht gespeichert: {}", e.getClass().getSimpleName());
        }
        count(status);
        if (status == DeliveryStatus.SENT && received != null) {
            Timer.builder("gymprint.rival.push.latency")
                .tag("kind", kind)
                .publishPercentiles(0.95)
                .register(meters)
                .record(Duration.between(received, now).isNegative() ? Duration.ZERO : Duration.between(received, now));
        }
    }

    private void count(DeliveryStatus status) {
        meters.counter("gymprint.rival.deliveries", "status", status.wire()).increment();
    }

    private static LocalTime time(String value) {
        try {
            return value == null ? null : LocalTime.parse(value);
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static String topic(UUID sender) {
        return "rival-" + sender.toString().replace("-", "").substring(0, 24);
    }

    // --- Reaktionen (#119, ADR 0092)

    /**
     * Zustand des Pushes einer Reaktion an den Absender der Mitteilung, beim Setzen festgelegt wie bei Mitteilungen:
     * Modus des Empfängers aus → nur Verlauf; er hat die reagierende Person stummgeschaltet → stumm; Ruhezeit → still;
     * sonst offen.
     */
    DeliveryStatus reactionStatus(EventRow event, UUID reactor, Instant now) {
        UUID recipient = event.ownerId();
        if (!access.isActive(recipient)) {
            return DeliveryStatus.OVERVIEW;
        }
        if (connections.muted(recipient, reactor)) {
            return DeliveryStatus.MUTED;
        }
        RivalProfile profile = profiles.findByIdAndOwnerId(recipient, recipient).orElse(null);
        if (profile != null && RivalEventRules.quiet(time(profile.getQuietFrom()), time(profile.getQuietTo()), LocalTime.ofInstant(now, zone(recipient)))) {
            return DeliveryStatus.QUIET;
        }
        return DeliveryStatus.PENDING;
    }

    void countReaction(DeliveryStatus status) {
        meters.counter("gymprint.rival.reactions", "status", status.wire()).increment();
    }

    /** Nach dem Commit einer Reaktion: sofort senden (TNFA-15, 10 Sekunden), im eigenen Thread wie {@link #sendNow}. Wirft nie. */
    public void sendReactionNow(UUID reactionId) {
        try {
            immediate.execute(() -> {
                try {
                    sendPendingReactions(reactionId);
                } catch (RuntimeException e) {
                    LOG.warn("Reaktion nicht sofort gesendet: {}", e.getClass().getSimpleName());
                }
            });
        } catch (RuntimeException e) {
            // Beim Herunterfahren abgelehnt: der nächste Lauf holt es nach
            LOG.warn("Reaktion nicht sofort gesendet: {}", e.getClass().getSimpleName());
        }
    }

    /** Sendet offene Reaktionen (alle oder eine); wartet, bis jede ein Ergebnis hat. */
    public int sendPendingReactions(UUID reactionId) {
        transactions.executeWithoutResult(status -> reactions.failStuck(clock.instant().minus(properties.events().stuckAfter())));
        int sent = 0;
        List<ReactionRow> claimed;
        do {
            claimed = transactions.execute(status -> reactions.claimPending(reactionId, BATCH, clock.instant()));
            if (claimed == null || claimed.isEmpty()) {
                break;
            }
            CompletableFuture.allOf(claimed.stream().map(this::sendReaction).toArray(CompletableFuture[]::new)).join();
            sent += claimed.size();
        } while (claimed.size() == BATCH);
        return sent;
    }

    private CompletableFuture<Void> sendReaction(ReactionRow reaction) {
        try {
            EventRow event = store.find(reaction.eventId()).orElse(null);
            if (event == null) {
                return CompletableFuture.completedFuture(null);
            }
            UUID recipient = event.ownerId();
            RivalProfile profile = profiles.findByIdAndOwnerId(recipient, recipient).orElse(null);
            boolean hidden = profile != null && profile.isHideDetails();
            String language = reactionOptions.language(recipient);
            String sender = accounts.get(reaction.ownerId()).getDisplayName();
            Instant received = reaction.reactedAt();
            if (!restores.mayNotify(received)) {
                // Von vor einer Wiederherstellung (#125, TNFA-15): vielleicht schon zugestellt, deshalb nur Verlauf
                finishReaction(reaction, DeliveryStatus.OVERVIEW, null);
                return CompletableFuture.completedFuture(null);
            }
            return push
                .send(recipient, null, PushOccasion.RIVAL_REACTION, topic(reaction.ownerId()), locale -> texts.reactionPush(reaction, sender, hidden, language))
                .handle((outcomes, failure) -> {
                    DeliveryStatus status = failure != null ? DeliveryStatus.FAILED : outcome(outcomes);
                    finishReaction(reaction, status, received);
                    return null;
                });
        } catch (RuntimeException e) {
            LOG.warn("Reaktion nicht gesendet: {}", e.getClass().getSimpleName());
            finishReaction(reaction, DeliveryStatus.FAILED, null);
            return CompletableFuture.completedFuture(null);
        }
    }

    private void finishReaction(ReactionRow reaction, DeliveryStatus status, Instant received) {
        Instant now = clock.instant();
        try {
            transactions.executeWithoutResult(tx -> reactions.finish(reaction.id(), reaction.version(), status, status == DeliveryStatus.SENT ? now : null));
        } catch (RuntimeException e) {
            LOG.warn("Zustand einer Reaktion nicht gespeichert: {}", e.getClass().getSimpleName());
        }
        countReaction(status);
        if (status == DeliveryStatus.SENT && received != null) {
            Duration latency = Duration.between(received, now);
            Timer.builder("gymprint.rival.push.latency").tag("kind", "reaction").publishPercentiles(0.95).register(meters).record(latency.isNegative() ? Duration.ZERO : latency);
        }
    }

    /** Für Tests und den Verlauf. */
    public Optional<DeliveryStatus> deliveryStatus(UUID eventId, UUID recipient) {
        return store.deliveryStatus(eventId, recipient);
    }
}
