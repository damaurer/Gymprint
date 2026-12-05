package app.gymprint.billing.repository;

import app.gymprint.billing.domain.BillingStatus;
import app.gymprint.exercise.domain.WireValue;
import java.sql.Date;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abrechnungskonten ({@code BillingAccount}, #255, ADR 0112) und Zeiträume ausgesetzter Kostenweitergabe. Eine Zeile je
 * Person; die Webhooks finden das Konto über die Stripe-Kundennummer. Keine Zahlungsmitteldaten.
 */
@Repository
public class BillingAccountStore {

    private final JdbcTemplate jdbc;

    public BillingAccountStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein Abrechnungskonto. */
    public record Account(
        UUID id,
        UUID ownerId,
        String customerId,
        String subscriptionId,
        BillingStatus status,
        LocalDate subscribedOn,
        long carryMicros,
        int deferredMonths,
        Integer termsVersion,
        Instant termsAcceptedAt,
        Instant lastPaidAt,
        Long lastPaidCents,
        long openCents,
        Instant createdAt
    ) {}

    /** Ein Zeitraum ausgesetzter Kostenweitergabe; {@code endsOn} leer = offen, sonst bis vor diesen Tag. */
    public record Exemption(UUID id, LocalDate startsOn, LocalDate endsOn) {
        public boolean covers(LocalDate day) {
            return !day.isBefore(startsOn) && (endsOn == null || day.isBefore(endsOn));
        }
    }

    private static final String COLUMNS =
        "id, owner_id, stripe_customer_id, stripe_subscription_id, status, subscribed_on, carry_micros, deferred_months, terms_version, " +
        "terms_accepted_at, last_paid_at, last_paid_cents, open_cents, created_at";

    public Optional<Account> find(UUID ownerId) {
        return jdbc.query("select " + COLUMNS + " from billing_account where owner_id = ?", BillingAccountStore::account, ownerId).stream().findFirst();
    }

    /** Konto zur Stripe-Kundennummer (Webhook). */
    public Optional<Account> findByCustomer(String customerId) {
        return jdbc.query("select " + COLUMNS + " from billing_account where stripe_customer_id = ?", BillingAccountStore::account, customerId).stream().findFirst();
    }

    /** Konto mit gesperrter Zeile für Änderungen in einer Transaktion. */
    public Optional<Account> lock(UUID ownerId) {
        return jdbc.query("select " + COLUMNS + " from billing_account where owner_id = ? for update", BillingAccountStore::account, ownerId).stream().findFirst();
    }

    /** Legt das Konto an, wenn es fehlt; {@code true}, wenn es neu ist. */
    public boolean create(UUID id, UUID ownerId, Instant now) {
        return (
            jdbc.update(
                """
                insert into billing_account (id, owner_id, status, carry_micros, deferred_months, open_cents, created_at, updated_at)
                values (?, ?, 'none', 0, 0, 0, ?, ?) on conflict (owner_id) do nothing
                """,
                id,
                ownerId,
                Timestamp.from(now),
                Timestamp.from(now)
            ) ==
            1
        );
    }

    /** Konten mit Abo, deren Verbrauch gemeldet wird. */
    public List<Account> subscribed() {
        return jdbc.query(
            "select " + COLUMNS + " from billing_account where stripe_subscription_id is not null and status in ('active', 'overdue') order by created_at",
            BillingAccountStore::account
        );
    }

    /** Alle Konten (Administration). */
    public List<Account> all() {
        return jdbc.query("select " + COLUMNS + " from billing_account", BillingAccountStore::account);
    }

    public void setCustomer(UUID ownerId, String customerId, Instant now) {
        jdbc.update("update billing_account set stripe_customer_id = ?, updated_at = ? where owner_id = ?", customerId, Timestamp.from(now), ownerId);
    }

    public void acceptTerms(UUID ownerId, int version, Instant now) {
        jdbc.update(
            "update billing_account set terms_version = ?, terms_accepted_at = ?, updated_at = ? where owner_id = ?",
            version,
            Timestamp.from(now),
            Timestamp.from(now),
            ownerId
        );
    }

    /** Abo besteht: aktiv ab {@code subscribedOn} (Tag in der Zone der Person). */
    public void activate(UUID ownerId, String subscriptionId, LocalDate subscribedOn, Instant now) {
        jdbc.update(
            """
            update billing_account set stripe_subscription_id = ?, status = case when status = 'overdue' then 'overdue' else 'active' end,
              subscribed_on = coalesce(?, subscribed_on), updated_at = ? where owner_id = ?
            """,
            subscriptionId,
            subscribedOn == null ? null : Date.valueOf(subscribedOn),
            Timestamp.from(now),
            ownerId
        );
    }

    public void setStatus(UUID ownerId, BillingStatus status, long openCents, Instant now) {
        jdbc.update(
            "update billing_account set status = ?, open_cents = ?, updated_at = ? where owner_id = ?",
            status.wire(),
            openCents,
            Timestamp.from(now),
            ownerId
        );
    }

    /** Abo beendet: ohne Abo, Zustand {@code canceled}. */
    public void cancel(UUID ownerId, Instant now) {
        jdbc.update(
            "update billing_account set stripe_subscription_id = null, status = 'canceled', updated_at = ? where owner_id = ?",
            Timestamp.from(now),
            ownerId
        );
    }

    public void paid(UUID ownerId, Instant at, long cents, Instant now) {
        jdbc.update(
            """
            update billing_account set last_paid_at = ?, last_paid_cents = ?, open_cents = 0,
              status = case when status = 'overdue' then 'active' else status end, updated_at = ? where owner_id = ?
            """,
            Timestamp.from(at),
            cents,
            Timestamp.from(now),
            ownerId
        );
    }

    public void setCarry(UUID ownerId, long carryMicros, Instant now) {
        jdbc.update("update billing_account set carry_micros = ?, updated_at = ? where owner_id = ?", carryMicros, Timestamp.from(now), ownerId);
    }

    public void setDeferredMonths(UUID ownerId, int months, Instant now) {
        jdbc.update("update billing_account set deferred_months = ?, updated_at = ? where owner_id = ?", months, Timestamp.from(now), ownerId);
    }

    public long countOverdue() {
        Long count = jdbc.queryForObject("select count(*) from billing_account where status = 'overdue'", Long.class);
        return count == null ? 0 : count;
    }

    // --- Kostenweitergabe ausgesetzt ---

    public List<Exemption> exemptions(UUID ownerId) {
        return jdbc.query(
            "select id, starts_on, ends_on from billing_exemption where owner_id = ? order by starts_on, created_at",
            (rs, row) -> new Exemption(rs.getObject(1, UUID.class), rs.getDate(2).toLocalDate(), rs.getDate(3) == null ? null : rs.getDate(3).toLocalDate()),
            ownerId
        );
    }

    public void openExemption(UUID ownerId, LocalDate startsOn, Instant now) {
        jdbc.update(
            "insert into billing_exemption (id, owner_id, starts_on, ends_on, created_at) values (?, ?, ?, null, ?)",
            UUID.randomUUID(),
            ownerId,
            Date.valueOf(startsOn),
            Timestamp.from(now)
        );
    }

    /** Schließt den offenen Zeitraum vor {@code endsOn}; ein Zeitraum ohne Tag verschwindet. */
    public void closeExemption(UUID ownerId, LocalDate endsOn) {
        jdbc.update("delete from billing_exemption where owner_id = ? and ends_on is null and starts_on >= ?", ownerId, Date.valueOf(endsOn));
        jdbc.update("update billing_exemption set ends_on = ? where owner_id = ? and ends_on is null", Date.valueOf(endsOn), ownerId);
    }

    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from billing_exemption where owner_id = ?", ownerId);
        jdbc.update("delete from billing_account where owner_id = ?", ownerId);
    }

    public long count(UUID ownerId) {
        Long count = jdbc.queryForObject(
            "select (select count(*) from billing_account where owner_id = ?) + (select count(*) from billing_exemption where owner_id = ?)",
            Long.class,
            ownerId,
            ownerId
        );
        return count == null ? 0 : count;
    }

    private static Account account(ResultSet rs, int row) throws SQLException {
        Date subscribedOn = rs.getDate("subscribed_on");
        long lastPaid = rs.getLong("last_paid_cents");
        Long lastPaidCents = rs.wasNull() ? null : lastPaid;
        int terms = rs.getInt("terms_version");
        Integer termsVersion = rs.wasNull() ? null : terms;
        return new Account(
            rs.getObject("id", UUID.class),
            rs.getObject("owner_id", UUID.class),
            rs.getString("stripe_customer_id"),
            rs.getString("stripe_subscription_id"),
            WireValue.parse(BillingStatus.class, rs.getString("status")),
            subscribedOn == null ? null : subscribedOn.toLocalDate(),
            rs.getLong("carry_micros"),
            rs.getInt("deferred_months"),
            termsVersion,
            instant(rs, "terms_accepted_at"),
            instant(rs, "last_paid_at"),
            lastPaidCents,
            rs.getLong("open_cents"),
            instant(rs, "created_at")
        );
    }

    static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toInstant();
    }
}
