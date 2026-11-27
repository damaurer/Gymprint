package app.gymprint.notification.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.notification.domain.PushSubscription;
import app.gymprint.notification.repository.PushSubscriptionRepository;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Push-Abonnements (#91): Der Export nennt die Geräte ohne Endpoint und Schlüssel (sie gehören dem
 * Gerät und dem Push-Dienst); der Import übernimmt nichts, weil ein Abonnement nur auf seinem Gerät entstehen kann. Die
 * Kontolöschung entfernt alle Abonnements.
 */
@Component
class PushSubscriptionDataContributor implements UserDataContributor {

    static final String SECTION = "push";
    static final String TYPE = "subscription";

    private final PushSubscriptionRepository subscriptions;

    PushSubscriptionDataContributor(PushSubscriptionRepository subscriptions) {
        this.subscriptions = subscriptions;
    }

    record SubscriptionRecord(UUID id, String deviceLabel, String platform, Instant createdAt, Instant lastSuccessAt) {}

    @Override
    public int getOrder() {
        return UserDataOrder.NOTIFICATIONS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(PushSubscription.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        for (PushSubscription subscription : subscriptions.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            writer.write(
                TYPE,
                new SubscriptionRecord(
                    subscription.getId(),
                    subscription.getDeviceLabel(),
                    subscription.getPlatform(),
                    subscription.getCreatedAt(),
                    subscription.getLastSuccessAt()
                )
            );
        }
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return new ImportResult(SECTION, 0, 0, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        subscriptions.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return subscriptions.countByOwnerId(ownerId);
    }
}
