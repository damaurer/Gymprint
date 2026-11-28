package app.gymprint.notification.service;

import app.gymprint.notification.domain.PushSubscription;
import app.gymprint.notification.repository.PushSubscriptionRepository;
import app.gymprint.notification.repository.PushSubscriptionStore;
import app.gymprint.settings.service.UserSettingsService;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.annotation.PreDestroy;
import java.net.URI;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Versand von Web Push an alle Geräte einer Person (#91, docs/02 §3.8, ADR 0064). Asynchron auf virtuellen Threads:
 * je Gerät eine Zustellung, bei 429, 5xx und Netzfehlern mit wachsendem Abstand und unter Beachtung von
 * {@code Retry-After} wiederholt; 404 und 410 löschen das Abonnement. Texte entstehen je Gerät in der Sprache der
 * Person (Einstellung, sonst Sprache der App beim Abonnieren, sonst Deutsch).
 *
 * <p>Protokolliert werden nur Anlass und Status, nie Texte, Endpoints oder Schlüssel (TNFA-05). Metriken:
 * {@code gymprint.push.deliveries} (Ergebnis je Zustellung, daraus die Zustellquote), {@code gymprint.push.retries},
 * {@code gymprint.push.latency} und {@code gymprint.push.subscriptions.removed}.
 */
@Service
public class PushDispatcher {

    private static final Logger LOG = LoggerFactory.getLogger(PushDispatcher.class);
    private static final Locale FALLBACK = Locale.GERMAN;

    private final PushSubscriptionRepository subscriptions;
    private final PushSubscriptionStore store;
    private final PushEndpoints endpoints;
    private final PushSender sender;
    private final VapidKeys vapid;
    private final UserSettingsService settings;
    private final JsonMapper json;
    private final PushProperties properties;
    private final Clock clock;
    private final MeterRegistry meters;
    private final app.gymprint.repository.DailyCounterStore counters;
    private final ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

    PushDispatcher(
        PushSubscriptionRepository subscriptions,
        PushSubscriptionStore store,
        PushEndpoints endpoints,
        PushSender sender,
        VapidKeys vapid,
        UserSettingsService settings,
        JsonMapper json,
        PushProperties properties,
        Clock clock,
        MeterRegistry meters,
        app.gymprint.repository.DailyCounterStore counters
    ) {
        this.counters = counters;
        this.subscriptions = subscriptions;
        this.store = store;
        this.endpoints = endpoints;
        this.sender = sender;
        this.vapid = vapid;
        this.settings = settings;
        this.json = json;
        this.properties = properties;
        this.clock = clock;
        this.meters = meters;
    }

    /** Ergebnis einer Zustellung an ein Gerät. */
    public enum Outcome {
        /** Der Push-Dienst hat die Nachricht angenommen. */
        DELIVERED,
        /** Abonnement ungültig (404/410), gelöscht. */
        GONE,
        /** Abgelehnt oder alle Versuche erfolglos. */
        FAILED,
    }

    /**
     * Sendet an alle Geräte der Person. Die Nachricht entsteht je Gerät für dessen Sprache. Ohne VAPID-Schlüssel oder
     * Geräte ist das Ergebnis leer. Aufrufer sollten außerhalb ihrer Transaktion senden (nach dem Commit).
     */
    public CompletableFuture<Map<UUID, Outcome>> send(UUID ownerId, PushOccasion occasion, Function<Locale, PushMessage> message) {
        return send(ownerId, null, occasion, null, message);
    }

    /**
     * Wie {@link #send(UUID, PushOccasion, Function)}, nur an ein Gerät ({@code subscriptionId}, {@code null} = alle)
     * und mit eigenem Thema ({@code topic}, {@code null} = Art des Anlasses), z. B. je Kontrahent.
     */
    public CompletableFuture<Map<UUID, Outcome>> send(
        UUID ownerId,
        UUID subscriptionId,
        PushOccasion occasion,
        String topic,
        Function<Locale, PushMessage> message
    ) {
        if (!vapid.enabled() || !enabled(ownerId, occasion)) {
            return CompletableFuture.completedFuture(Map.of());
        }
        Instant started = clock.instant();
        String userLanguage = settings.language(ownerId);
        List<CompletableFuture<Map.Entry<UUID, Outcome>>> deliveries = new ArrayList<>();
        for (PushSubscription subscription : subscriptions.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            if (subscriptionId != null && !subscriptionId.equals(subscription.getId())) {
                continue;
            }
            Delivery delivery = prepare(subscription, occasion, topic, message.apply(locale(userLanguage, subscription.getLanguage())));
            deliveries.add(CompletableFuture.supplyAsync(() -> Map.entry(delivery.id(), deliver(delivery, started)), executor));
        }
        return CompletableFuture.allOf(deliveries.toArray(CompletableFuture[]::new)).thenApply(done -> {
            Map<UUID, Outcome> result = new LinkedHashMap<>();
            deliveries.forEach(future -> {
                Map.Entry<UUID, Outcome> entry = future.join();
                result.put(entry.getKey(), entry.getValue());
            });
            return result;
        });
    }

    /**
     * Jeder Anlass ist einzeln abschaltbar (#92, docs/02 §3.8); ein abgeschalteter Anlass erzeugt keinen Versand. Der
     * Test aus den Einstellungen geht immer; Kontrahenten haben eigene Regeln (#115 ff.).
     */
    boolean enabled(UUID ownerId, PushOccasion occasion) {
        return switch (occasion) {
            case TEST, RIVAL_STARTED, RIVAL_RECORD, RIVAL_REACTION -> true;
            case REMINDER -> settings.notifications(ownerId).reminderEnabled();
            case PLAN_PROPOSAL -> settings.notifications(ownerId).planProposal();
            case PLAN_PROPOSAL_EXPIRING -> settings.notifications(ownerId).proposalExpiring();
            case COACH_ANSWER -> settings.notifications(ownerId).coachAnswer();
        };
    }

    /** Ein Gerät, vorbereitet im aufrufenden Thread (Entität nicht über Threads teilen). */
    private record Delivery(UUID id, String endpoint, byte[] payload, String p256dh, String auth, PushOccasion occasion, String topic) {}

    private Delivery prepare(PushSubscription subscription, PushOccasion occasion, String topic, PushMessage message) {
        byte[] payload = json.writeValueAsBytes(payload(occasion, message));
        if (payload.length > WebPushEncryption.MAX_PLAINTEXT) {
            throw new IllegalArgumentException("Nutzlast zu groß");
        }
        return new Delivery(
            subscription.getId(),
            subscription.getEndpoint(),
            payload,
            subscription.getP256dh(),
            subscription.getAuth(),
            occasion,
            topic(topic == null ? occasion.kind() : topic)
        );
    }

    /** Format, das {@code sw.ts} liest. */
    private static Map<String, Object> payload(PushOccasion occasion, PushMessage message) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("kind", occasion.kind());
        payload.put("title", message.title());
        payload.put("body", message.body());
        payload.put("url", message.url());
        payload.put("tag", message.tag() == null ? "gp-" + occasion.kind() : message.tag());
        if (!message.actions().isEmpty()) {
            payload.put("actions", message.actions());
        }
        return payload;
    }

    private Outcome deliver(Delivery delivery, Instant started) {
        URI endpoint = endpoints.parse(delivery.endpoint());
        if (endpoint == null) {
            // Freigabeliste geändert: Abonnement passt nicht mehr
            return finish(delivery, Outcome.FAILED, "endpoint-not-allowed");
        }
        byte[] body;
        try {
            body = WebPushEncryption.encrypt(delivery.payload(), EcKeys.decode(delivery.p256dh()), EcKeys.decode(delivery.auth()));
        } catch (GeneralSecurityException | IllegalArgumentException e) {
            // Schlüssel des Geräts unbrauchbar: neu abonnieren hilft, das Abonnement taugt nicht mehr
            removed(store.deleteGone(delivery.id(), delivery.endpoint()), "invalid-keys");
            return finish(delivery, Outcome.GONE, "invalid-keys");
        }
        Duration delay = properties.initialRetryDelay();
        Instant expires = started.plus(delivery.occasion().ttl());
        for (int attempt = 1; ; attempt++) {
            PushSender.Response response = sender.send(endpoint, body, delivery.occasion(), delivery.topic());
            if (response.delivered()) {
                Instant now = clock.instant();
                store.markDelivered(delivery.id(), now);
                Timer.builder("gymprint.push.latency").tag("kind", delivery.occasion().kind()).register(meters).record(Duration.between(started, now));
                return finish(delivery, Outcome.DELIVERED, "delivered");
            }
            if (response.gone()) {
                removed(store.deleteGone(delivery.id(), delivery.endpoint()), "gone");
                return finish(delivery, Outcome.GONE, "gone");
            }
            if (!response.retryable() || attempt >= properties.maxAttempts()) {
                LOG.warn("Push nicht zugestellt: Anlass {}, Status {}, Versuch {}", delivery.occasion().kind(), response.status(), attempt);
                return finish(delivery, Outcome.FAILED, "failed");
            }
            Duration wait = response.retryAfter() != null ? response.retryAfter() : delay;
            if (wait.compareTo(properties.maxRetryDelay()) > 0 || clock.instant().plus(wait).isAfter(expires)) {
                LOG.warn("Push nicht zugestellt: Anlass {}, Status {}, Wartezeit zu lang", delivery.occasion().kind(), response.status());
                return finish(delivery, Outcome.FAILED, "failed");
            }
            meters.counter("gymprint.push.retries", "kind", delivery.occasion().kind(), "status", Integer.toString(response.status())).increment();
            if (!sleep(wait)) {
                return finish(delivery, Outcome.FAILED, "failed");
            }
            delay = min(delay.multipliedBy(2), properties.maxRetryDelay());
        }
    }

    /** Präfix der Tageszähler je Ergebnis (#103): {@code push.delivered}, {@code push.gone}, {@code push.failed}. */
    public static final String DELIVERY_COUNTER = "push.";

    private Outcome finish(Delivery delivery, Outcome outcome, String result) {
        meters.counter("gymprint.push.deliveries", "kind", delivery.occasion().kind(), "outcome", result).increment();
        try {
            // Zustellquote der Kennzahlenseite: nur Summen je Tag, kein Gerät, keine Person
            counters.increment(java.time.LocalDate.ofInstant(clock.instant(), java.time.ZoneOffset.UTC), DELIVERY_COUNTER + outcome.name().toLowerCase(java.util.Locale.ROOT));
        } catch (RuntimeException e) {
            LOG.debug("Tageszähler der Zustellung nicht geschrieben ({})", e.getClass().getSimpleName());
        }
        return outcome;
    }

    private void removed(boolean deleted, String reason) {
        if (deleted) {
            meters.counter("gymprint.push.subscriptions.removed", "reason", reason).increment();
        }
    }

    private static boolean sleep(Duration wait) {
        try {
            Thread.sleep(wait);
            return true;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    /** Erlaubte Zeichen für {@code Topic} (RFC 8030 §5.4: Base64url, höchstens 32). */
    static String topic(String value) {
        String cleaned = value.replaceAll("[^A-Za-z0-9_-]", "-");
        return cleaned.length() > 32 ? cleaned.substring(0, 32) : cleaned;
    }

    static Locale locale(String userLanguage, String deviceLanguage) {
        for (String language : new String[] { userLanguage, deviceLanguage }) {
            if (language != null && (language.startsWith("de") || language.startsWith("en"))) {
                return Locale.forLanguageTag(language.substring(0, 2));
            }
        }
        return FALLBACK;
    }

    @PreDestroy
    void close() {
        executor.shutdownNow();
    }

}
