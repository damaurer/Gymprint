package app.gymprint.billing.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingRecordStore;
import app.gymprint.billing.repository.BillingRecordStore.Closure;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Abrechnung (#255, ADR 0112): Der Export enthält Konto (Kundennummer, Zustand, Bestätigung der
 * Nutzungsvereinbarung), Zeiträume ohne Weitergabe, Meldungen je Tag mit Kurs und Rechnungen mit Gebühren, nie
 * Zahlungsmitteldaten (die kennt nur Stripe). Nicht importiert: Abrechnungen sind an das Konto bei Stripe gebunden. Die
 * Kontolöschung meldet den noch nicht gemeldeten Verbrauch bis heute und legt einen Abschluss ohne Personenbezug an
 * ({@code billing_closure}: melden, Abo kündigen mit Schlussrechnung), dann löscht sie alle Zeilen der Person.
 */
@Component
class BillingDataContributor implements UserDataContributor {

    static final String SECTION = "billing";

    private final BillingAccountStore accounts;
    private final BillingRecordStore records;
    private final BillingReporter reporter;
    private final BillingAccounts rules;
    private final Clock clock;

    BillingDataContributor(BillingAccountStore accounts, BillingRecordStore records, BillingReporter reporter, BillingAccounts rules, Clock clock) {
        this.accounts = accounts;
        this.records = records;
        this.reporter = reporter;
        this.rules = rules;
        this.clock = clock;
    }

    record AccountRecord(
        String stripeCustomerId,
        String status,
        LocalDate subscribedOn,
        Integer termsVersion,
        Instant termsAcceptedAt,
        Instant lastPaidAt,
        Long lastPaidCents,
        long openCents,
        int deferredMonths,
        Instant createdAt
    ) {}

    record ExemptionRecord(LocalDate startsOn, LocalDate endsOn) {}

    record ReportRecord(LocalDate date, long costMicros, String currency, BigDecimal rate, long eurMicros, long cents, String status, Instant sentAt) {}

    record InvoiceRecord(
        String id,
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

    @Override
    public int getOrder() {
        return UserDataOrder.BILLING;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of();
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        accounts
            .find(ownerId)
            .ifPresent(account ->
                writer.write(
                    "account",
                    new AccountRecord(
                        account.customerId(),
                        account.status().wire(),
                        account.subscribedOn(),
                        account.termsVersion(),
                        account.termsAcceptedAt(),
                        account.lastPaidAt(),
                        account.lastPaidCents(),
                        account.openCents(),
                        account.deferredMonths(),
                        account.createdAt()
                    )
                )
            );
        accounts.exemptions(ownerId).forEach(e -> writer.write("exemption", new ExemptionRecord(e.startsOn(), e.endsOn())));
        records.reports(ownerId, r ->
            writer.write("usageReport", new ReportRecord(r.date(), r.costMicros(), r.currency(), r.rate(), r.eurMicros(), r.cents(), r.status(), r.sentAt()))
        );
        records.invoices(ownerId, i ->
            writer.write(
                "invoice",
                new InvoiceRecord(
                    i.id(),
                    i.aiCents(),
                    i.feeCents(),
                    i.paymentKind(),
                    i.outcome(),
                    i.status(),
                    i.amountDueCents(),
                    i.actualFeeCents(),
                    i.adjustmentCents(),
                    i.createdAt(),
                    i.paidAt()
                )
            )
        );
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return ImportResult.empty(SECTION);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        Optional<Account> found = accounts.find(ownerId);
        if (found.isPresent() && found.get().customerId() != null) {
            Account account = found.get();
            if (account.subscriptionId() != null) {
                // auch der laufende Tag: bis morgen in der Zone der Person
                reporter.prepare(ownerId, rules.today(ownerId).plusDays(1));
            }
            long cents = records.pendingCents(ownerId);
            if (account.subscriptionId() != null || cents > 0) {
                records.insertClosure(new Closure(UUID.randomUUID(), account.customerId(), account.subscriptionId(), cents, UUID.randomUUID(), 0), clock.instant());
            }
        }
        records.deleteAll(ownerId);
        accounts.deleteAll(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return accounts.count(ownerId) + records.count(ownerId);
    }
}
