package app.gymprint.notification.service;

import app.gymprint.notification.domain.PushSubscription;
import app.gymprint.notification.repository.PushSubscriptionRepository;
import app.gymprint.notification.repository.PushSubscriptionStore;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.MeterRegistry;
import java.security.GeneralSecurityException;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Push-Abonnements je Gerät (#91, FA-NOTI-05, FA-SET-09): anlegen oder erneuern, auflisten, einzeln entfernen und eine
 * Testbenachrichtigung senden. Ein Endpoint gehört immer nur einer Person.
 */
@Service
public class PushSubscriptionService {

    private final PushSubscriptionRepository subscriptions;
    private final PushSubscriptionStore store;
    private final PushEndpoints endpoints;
    private final VapidKeys vapid;
    private final PushDispatcher dispatcher;
    private final MessageSource messages;
    private final MeterRegistry meters;

    PushSubscriptionService(
        PushSubscriptionRepository subscriptions,
        PushSubscriptionStore store,
        PushEndpoints endpoints,
        VapidKeys vapid,
        PushDispatcher dispatcher,
        MessageSource messages,
        MeterRegistry meters
    ) {
        this.subscriptions = subscriptions;
        this.store = store;
        this.endpoints = endpoints;
        this.vapid = vapid;
        this.dispatcher = dispatcher;
        this.messages = messages;
        this.meters = meters;
    }

    /**
     * Anmeldung eines Geräts.
     *
     * @param id bekanntes Abonnement dieses Geräts (Erneuern beim Öffnen der App); unbekannt = 404, dann wurde das Gerät
     *     anderswo entfernt und abonniert nicht von selbst neu
     * @param previousEndpoint alter Endpoint (Service Worker nach {@code pushsubscriptionchange}); unbekannt = 404
     */
    public record Registration(
        UUID id,
        String endpoint,
        String p256dh,
        String auth,
        String deviceLabel,
        String platform,
        String language,
        String previousEndpoint
    ) {}

    /** Ein Gerät unter Einstellungen → Geräte; nie Endpoint oder Schlüssel. */
    public record SubscriptionDto(UUID id, String deviceLabel, String platform, Instant createdAt, Instant lastSuccessAt) {
        static SubscriptionDto of(PushSubscription subscription) {
            return new SubscriptionDto(
                subscription.getId(),
                subscription.getDeviceLabel(),
                subscription.getPlatform(),
                subscription.getCreatedAt(),
                subscription.getLastSuccessAt()
            );
        }
    }

    public record TestDto(int devices) {}

    /** Öffentlicher VAPID-Schlüssel; 503 {@code push-unavailable}, wenn Web Push nicht eingerichtet ist. */
    public String publicKey() {
        if (!vapid.enabled()) {
            throw PushErrors.unavailable();
        }
        return vapid.publicKey();
    }

    @Transactional
    public SubscriptionDto register(UUID ownerId, Registration registration) {
        if (!vapid.enabled()) {
            throw PushErrors.unavailable();
        }
        if (endpoints.parse(registration.endpoint()) == null) {
            throw PushErrors.endpointNotAllowed();
        }
        checkKeys(registration.p256dh(), registration.auth());

        PushSubscription subscription;
        if (registration.id() != null) {
            subscription = subscriptions.requireOwned(registration.id(), ownerId);
        } else if (registration.previousEndpoint() != null) {
            subscription = subscriptions.findByOwnerIdAndEndpoint(ownerId, registration.previousEndpoint()).orElseThrow(NotFoundException::new);
        } else {
            subscription = subscriptions
                .findByOwnerIdAndEndpoint(ownerId, registration.endpoint())
                .orElseGet(() -> new PushSubscription(UUID.randomUUID(), ownerId));
        }
        // Kontowechsel ohne Abmelden: Die vorherige Person erreicht dieses Gerät nicht mehr; eine eigene Doppelung entfällt
        store.releaseEndpoint(registration.endpoint(), subscription.getId());
        subscription.setKeys(registration.endpoint(), registration.p256dh(), registration.auth());
        if (registration.deviceLabel() != null) {
            subscription.setDeviceLabel(truncate(registration.deviceLabel().strip(), PushSubscription.LABEL_LENGTH));
        }
        if (registration.platform() != null) {
            subscription.setPlatform(registration.platform());
        }
        if (registration.language() != null) {
            subscription.setLanguage(registration.language());
        }
        return SubscriptionDto.of(subscriptions.saveAndFlush(subscription));
    }

    @Transactional(readOnly = true)
    public List<SubscriptionDto> list(UUID ownerId) {
        return subscriptions.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).stream().map(SubscriptionDto::of).toList();
    }

    /** Entfernt ein Gerät; danach erhält es nichts mehr (FA-NOTI-05). Fremde IDs ergeben 404. */
    @Transactional
    public void remove(UUID ownerId, UUID id) {
        if (subscriptions.deleteByIdAndOwnerId(id, ownerId) == 0) {
            throw new NotFoundException();
        }
        meters.counter("gymprint.push.subscriptions.removed", "reason", "device").increment();
    }

    /**
     * „Test senden“ an ein Gerät ({@code subscriptionId}) oder alle Geräte; die Zustellung läuft im Hintergrund.
     * Das Ergebnis je Gerät steht danach als „letzte Zustellung“ in der Liste.
     */
    public TestDto sendTest(UUID ownerId, UUID subscriptionId) {
        if (!vapid.enabled()) {
            throw PushErrors.unavailable();
        }
        List<SubscriptionDto> devices = list(ownerId);
        if (subscriptionId != null && devices.stream().noneMatch(device -> device.id().equals(subscriptionId))) {
            throw new NotFoundException();
        }
        if (devices.isEmpty()) {
            throw PushErrors.noDevices();
        }
        test(ownerId, subscriptionId);
        return new TestDto(subscriptionId == null ? devices.size() : 1);
    }

    /** Für Tests: dieselbe Testbenachrichtigung mit Ergebnis je Gerät. */
    public CompletableFuture<Map<UUID, PushDispatcher.Outcome>> test(UUID ownerId, UUID subscriptionId) {
        return dispatcher.send(ownerId, subscriptionId, PushOccasion.TEST, null, locale ->
            new PushMessage(text("push.test.title", locale), text("push.test.body", locale), "/settings/devices")
        );
    }

    private String text(String key, Locale locale) {
        return messages.getMessage(key, null, locale);
    }

    private static void checkKeys(String p256dh, String auth) {
        try {
            EcKeys.publicKey(EcKeys.decode(p256dh));
            if (EcKeys.decode(auth).length != 16) {
                throw PushErrors.invalidKeys();
            }
        } catch (GeneralSecurityException | IllegalArgumentException | NullPointerException e) {
            throw PushErrors.invalidKeys();
        }
    }

    private static String truncate(String value, int length) {
        return value.length() > length ? value.substring(0, length) : value;
    }
}
