package app.gymprint.notification.repository;

import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Technische Zugriffe auf Push-Abonnements ohne Eigentümer (#91): Ein Endpoint gehört höchstens einer Person, und der
 * Versand räumt ungültige Abonnements nach der Antwort des Push-Dienstes auf. Liefert nie Endpoint oder Schlüssel.
 */
@Repository
public class PushSubscriptionStore {

    private final JdbcTemplate jdbc;

    public PushSubscriptionStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * Entfernt den Endpoint bei allen anderen Abonnements, auch anderer Personen (Kontowechsel auf einem Gerät ohne
     * Abmelden): Benachrichtigungen der vorherigen Person sollen dieses Gerät nicht mehr erreichen.
     */
    public int releaseEndpoint(String endpoint, UUID keepId) {
        return jdbc.update("delete from push_subscription where endpoint = ? and id <> ?", endpoint, keepId);
    }

    /** Push-Dienst meldet 404 oder 410: Das Abonnement gibt es nicht mehr. Nur, wenn der Endpoint noch derselbe ist. */
    public boolean deleteGone(UUID id, String endpoint) {
        return jdbc.update("delete from push_subscription where id = ? and endpoint = ?", id, endpoint) > 0;
    }

    /** Letzte erfolgreiche Zustellung; ohne Version, damit der Versand keine Änderung des Geräts überschreibt. */
    public void markDelivered(UUID id, Instant at) {
        jdbc.update(
            "update push_subscription set last_success_at = ? where id = ? and (last_success_at is null or last_success_at < ?)",
            java.sql.Timestamp.from(at),
            id,
            java.sql.Timestamp.from(at)
        );
    }

    /** Anzahl aller Abonnements, für die Metrik der Administration. */
    public long count() {
        Long count = jdbc.queryForObject("select count(*) from push_subscription", Long.class);
        return count == null ? 0 : count;
    }
}
