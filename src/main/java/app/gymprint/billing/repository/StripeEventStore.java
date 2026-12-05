package app.gymprint.billing.repository;

import java.sql.Timestamp;
import java.time.Instant;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Verarbeitete Webhook-Ereignisse von Stripe (#255): nur Nummer, Art und Zeitpunkt, für die Idempotenz. */
@Repository
public class StripeEventStore {

    private final JdbcTemplate jdbc;

    public StripeEventStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Merkt das Ereignis vor; {@code false}, wenn es schon verarbeitet ist. */
    public boolean claim(String id, String type, Instant now) {
        return jdbc.update("insert into billing_webhook_event (id, type, received_at) values (?, ?, ?) on conflict (id) do nothing", id, type, Timestamp.from(now)) == 1;
    }

    /** Ereignisse vor {@code before} (Aufbewahrung). */
    public int deleteOlderThan(Instant before, int limit) {
        return jdbc.update(
            "delete from billing_webhook_event where ctid = any(array(select ctid from billing_webhook_event where received_at < ? limit ?))",
            Timestamp.from(before),
            limit
        );
    }
}
