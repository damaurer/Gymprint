package app.gymprint.billing.repository;

import java.math.BigDecimal;
import java.sql.Date;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Meldungen des Tagesverbrauchs an Stripe ({@code billing_usage_report}, genau eine je Person und Tag), Rechnungen
 * ({@code billing_invoice}) und der Abschluss gelöschter Konten ({@code billing_closure}, ohne Personenbezug) (#255).
 */
@Repository
public class BillingRecordStore {

    private final JdbcTemplate jdbc;

    public BillingRecordStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Status einer Meldung. */
    public static final String PENDING = "pending";
    public static final String SENT = "sent";
    public static final String EMPTY = "empty";
    public static final String EXEMPT = "exempt";
    public static final String DISCARDED = "discarded";

    /** Meldung eines Tages. */
    public record Report(
        UUID ownerId,
        LocalDate date,
        long costMicros,
        String currency,
        BigDecimal rate,
        long eurMicros,
        long cents,
        UUID identifier,
        String status,
        Instant createdAt,
        Instant sentAt
    ) {}

    /** Noch nicht bei Stripe angekommene Meldung mit Kundennummer. */
    public record Pending(UUID ownerId, LocalDate date, String customerId, long cents, UUID identifier) {}

    /** Eine Rechnung. */
    public record Invoice(
        String id,
        UUID ownerId,
        long aiCents,
        long feeCents,
        String paymentKind,
        String outcome,
        String status,
        Long amountDueCents,
        Long actualFeeCents,
        Long adjustmentCents,
        Instant createdAt,
        Instant paidAt
    ) {}

    /** Abschluss eines gelöschten Kontos. */
    public record Closure(UUID id, String customerId, String subscriptionId, long cents, UUID identifier, int attempts) {}

    // --- Meldungen ---

    /** Tage mit Meldung (jeder Status) von {@code from} bis vor {@code until}. */
    public Set<LocalDate> reportedDays(UUID ownerId, LocalDate from, LocalDate until) {
        return new HashSet<>(
            jdbc.query(
                "select usage_date from billing_usage_report where owner_id = ? and usage_date >= ? and usage_date < ?",
                (rs, row) -> rs.getDate(1).toLocalDate(),
                ownerId,
                Date.valueOf(from),
                Date.valueOf(until)
            )
        );
    }

    /** Legt die Meldung an; {@code false}, wenn es für den Tag schon eine gibt. */
    public boolean insert(Report report) {
        return (
            jdbc.update(
                """
                insert into billing_usage_report (owner_id, usage_date, cost_micros, currency, rate, eur_micros, cents, identifier, status, created_at, sent_at)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) on conflict (owner_id, usage_date) do nothing
                """,
                report.ownerId(),
                Date.valueOf(report.date()),
                report.costMicros(),
                report.currency(),
                report.rate(),
                report.eurMicros(),
                report.cents(),
                report.identifier(),
                report.status(),
                Timestamp.from(report.createdAt()),
                report.sentAt() == null ? null : Timestamp.from(report.sentAt())
            ) ==
            1
        );
    }

    public void markSent(UUID ownerId, LocalDate date, Instant at) {
        jdbc.update(
            "update billing_usage_report set status = 'sent', sent_at = ? where owner_id = ? and usage_date = ? and status = 'pending'",
            Timestamp.from(at),
            ownerId,
            Date.valueOf(date)
        );
    }

    /** Offene Meldungen mit Kundennummer, älteste zuerst. */
    public List<Pending> pending() {
        return jdbc.query(
            """
            select r.owner_id, r.usage_date, a.stripe_customer_id, r.cents, r.identifier from billing_usage_report r
            join billing_account a on a.owner_id = r.owner_id
            where r.status = 'pending' and a.stripe_customer_id is not null order by r.usage_date, r.owner_id
            """,
            (rs, row) -> new Pending(rs.getObject(1, UUID.class), rs.getDate(2).toLocalDate(), rs.getString(3), rs.getLong(4), rs.getObject(5, UUID.class))
        );
    }

    /** Offene Meldungen, die seit {@code before} hängen (Administration). */
    public long countStalePending(Instant before) {
        Long count = jdbc.queryForObject(
            "select (select count(*) from billing_usage_report where status = 'pending' and created_at < ?) + (select count(*) from billing_closure where created_at < ?)",
            Long.class,
            Timestamp.from(before),
            Timestamp.from(before)
        );
        return count == null ? 0 : count;
    }

    /** Offene Meldungen einer Person (Kontolöschung meldet sie mit dem Abschluss). */
    public long pendingCents(UUID ownerId) {
        Long cents = jdbc.queryForObject("select coalesce(sum(cents), 0) from billing_usage_report where owner_id = ? and status = 'pending'", Long.class, ownerId);
        return cents == null ? 0 : cents;
    }

    public void reports(UUID ownerId, Consumer<Report> sink) {
        jdbc.query(
            """
            select owner_id, usage_date, cost_micros, currency, rate, eur_micros, cents, identifier, status, created_at, sent_at
            from billing_usage_report where owner_id = ? order by usage_date
            """,
            rs -> {
                sink.accept(
                    new Report(
                        rs.getObject(1, UUID.class),
                        rs.getDate(2).toLocalDate(),
                        rs.getLong(3),
                        rs.getString(4),
                        rs.getBigDecimal(5),
                        rs.getLong(6),
                        rs.getLong(7),
                        rs.getObject(8, UUID.class),
                        rs.getString(9),
                        BillingAccountStore.instant(rs, "created_at"),
                        BillingAccountStore.instant(rs, "sent_at")
                    )
                );
            },
            ownerId
        );
    }

    // --- Rechnungen ---

    public boolean insertInvoice(Invoice invoice) {
        return (
            jdbc.update(
                """
                insert into billing_invoice (id, owner_id, ai_cents, fee_cents, payment_kind, outcome, status, amount_due_cents, created_at)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?) on conflict (id) do nothing
                """,
                invoice.id(),
                invoice.ownerId(),
                invoice.aiCents(),
                invoice.feeCents(),
                invoice.paymentKind(),
                invoice.outcome(),
                invoice.status(),
                invoice.amountDueCents(),
                Timestamp.from(invoice.createdAt())
            ) ==
            1
        );
    }

    public Optional<Invoice> invoice(String id) {
        return jdbc.query("select " + INVOICE + " from billing_invoice where id = ?", (rs, row) -> invoice(rs), id).stream().findFirst();
    }

    public void invoicePaid(String id, Instant paidAt, long amountPaid, Long actualFee, Long adjustment) {
        jdbc.update(
            "update billing_invoice set status = 'paid', paid_at = ?, amount_due_cents = ?, actual_fee_cents = ?, adjustment_cents = ? where id = ?",
            Timestamp.from(paidAt),
            amountPaid,
            actualFee,
            adjustment,
            id
        );
    }

    public void invoiceStatus(String id, String status, Long amountDueCents) {
        jdbc.update("update billing_invoice set status = ?, amount_due_cents = coalesce(?, amount_due_cents) where id = ?", status, amountDueCents, id);
    }

    /** Rechnungen mit offener Zahlung einer Person, außer {@code exceptId}. */
    public long countUnpaid(UUID ownerId, String exceptId) {
        Long count = jdbc.queryForObject(
            "select count(*) from billing_invoice where owner_id = ? and status = 'overdue' and id <> ?",
            Long.class,
            ownerId,
            exceptId
        );
        return count == null ? 0 : count;
    }

    public void invoices(UUID ownerId, Consumer<Invoice> sink) {
        jdbc.query("select " + INVOICE + " from billing_invoice where owner_id = ? order by created_at", rs -> {
            sink.accept(invoice(rs));
        }, ownerId);
    }

    private static final String INVOICE =
        "id, owner_id, ai_cents, fee_cents, payment_kind, outcome, status, amount_due_cents, actual_fee_cents, adjustment_cents, created_at, paid_at";

    private static Invoice invoice(java.sql.ResultSet rs) throws java.sql.SQLException {
        return new Invoice(
            rs.getString("id"),
            rs.getObject("owner_id", UUID.class),
            rs.getLong("ai_cents"),
            rs.getLong("fee_cents"),
            rs.getString("payment_kind"),
            rs.getString("outcome"),
            rs.getString("status"),
            nullableLong(rs, "amount_due_cents"),
            nullableLong(rs, "actual_fee_cents"),
            nullableLong(rs, "adjustment_cents"),
            BillingAccountStore.instant(rs, "created_at"),
            BillingAccountStore.instant(rs, "paid_at")
        );
    }

    private static Long nullableLong(java.sql.ResultSet rs, String column) throws java.sql.SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }

    // --- Abschluss gelöschter Konten ---

    public void insertClosure(Closure closure, Instant now) {
        jdbc.update(
            "insert into billing_closure (id, stripe_customer_id, stripe_subscription_id, cents, identifier, attempts, created_at) values (?, ?, ?, ?, ?, 0, ?)",
            closure.id(),
            closure.customerId(),
            closure.subscriptionId(),
            closure.cents(),
            closure.identifier(),
            Timestamp.from(now)
        );
    }

    public List<Closure> closures() {
        return jdbc.query(
            "select id, stripe_customer_id, stripe_subscription_id, cents, identifier, attempts from billing_closure order by created_at",
            (rs, row) -> new Closure(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getLong(4), rs.getObject(5, UUID.class), rs.getInt(6))
        );
    }

    /** Verbrauch ist gemeldet: nur noch das Abo kündigen. */
    public void closureReported(UUID id) {
        jdbc.update("update billing_closure set cents = 0 where id = ?", id);
    }

    public void closureFailed(UUID id) {
        jdbc.update("update billing_closure set attempts = attempts + 1 where id = ?", id);
    }

    public void deleteClosure(UUID id) {
        jdbc.update("delete from billing_closure where id = ?", id);
    }

    // --- Löschen ---

    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from billing_usage_report where owner_id = ?", ownerId);
        jdbc.update("delete from billing_invoice where owner_id = ?", ownerId);
    }

    public long count(UUID ownerId) {
        Long count = jdbc.queryForObject(
            "select (select count(*) from billing_usage_report where owner_id = ?) + (select count(*) from billing_invoice where owner_id = ?)",
            Long.class,
            ownerId,
            ownerId
        );
        return count == null ? 0 : count;
    }

    /** Meldungen vor {@code before} (Aufbewahrung). */
    public int deleteReportsBefore(LocalDate before, int limit) {
        return jdbc.update(
            "delete from billing_usage_report where ctid = any(array(select ctid from billing_usage_report where usage_date < ? and status <> 'pending' limit ?))",
            Date.valueOf(before),
            limit
        );
    }

    /** Rechnungen vor {@code before} (Aufbewahrung). */
    public int deleteInvoicesBefore(Instant before, int limit) {
        return jdbc.update(
            "delete from billing_invoice where ctid = any(array(select ctid from billing_invoice where created_at < ? limit ?))",
            Timestamp.from(before),
            limit
        );
    }
}
