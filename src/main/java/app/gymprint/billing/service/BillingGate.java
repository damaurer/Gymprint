package app.gymprint.billing.service;

import app.gymprint.ai.service.AiBillingGate;
import app.gymprint.ai.service.AiUnavailableException;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingRecordStore;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Sperre des KI-Trainers durch die Abrechnung (#255, ADR 0112): nur, wenn die Abrechnung an ist und die Kosten der
 * Person heute weitergegeben werden. Dann braucht es ein Abo mit Zahlungsmittel ({@code active}); eine Rechnung, die
 * nach dem letzten Einzugsversuch offen ist ({@code overdue}), sperrt bis zur Zahlung. Alle anderen Funktionen bleiben.
 */
@Component
class BillingGate implements AiBillingGate {

    /** Meldungen, die so lange hängen, erscheinen als offener Punkt in der Administration. */
    static final Duration STALE = Duration.ofDays(1);

    private final BillingProperties properties;
    private final BillingAccountStore accounts;
    private final BillingRecordStore records;
    private final BillingAccounts rules;
    private final Clock clock;

    BillingGate(BillingProperties properties, BillingAccountStore accounts, BillingRecordStore records, BillingAccounts rules, Clock clock) {
        this.properties = properties;
        this.accounts = accounts;
        this.records = records;
        this.rules = rules;
        this.clock = clock;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<AiUnavailableException.Reason> blocked(UUID ownerId) {
        if (!properties.enabled()) {
            return Optional.empty();
        }
        Optional<Account> account = accounts.find(ownerId);
        if (!rules.passThrough(ownerId, rules.today(ownerId), account.isPresent())) {
            return Optional.empty();
        }
        return switch (account.map(Account::status).orElse(app.gymprint.billing.domain.BillingStatus.NONE)) {
            case ACTIVE -> Optional.empty();
            case OVERDUE -> Optional.of(AiUnavailableException.Reason.PAYMENT_OVERDUE);
            case NONE, CANCELED -> Optional.of(AiUnavailableException.Reason.PAYMENT_REQUIRED);
        };
    }

    @Override
    @Transactional(readOnly = true)
    public long openItems() {
        if (!properties.enabled()) {
            return 0;
        }
        return accounts.countOverdue() + records.countStalePending(clock.instant().minus(STALE));
    }
}
