package app.gymprint.billing.service;

import app.gymprint.ai.service.AiCostService;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingAccountStore.Exemption;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Gemeinsame Regeln der Abrechnungskonten (#255, ADR 0112): Anlegen mit dem Standard für neue Mitglieder
 * ({@code pass-through-default}: aus = sofort ein offener Zeitraum „Betreiber trägt die Kosten“), Tagesgrenzen in der
 * Zeitzone der Person und die Frage, ob die Kosten an einem Tag weitergegeben werden.
 */
@Component
class BillingAccounts {

    private final BillingAccountStore accounts;
    private final BillingProperties properties;
    private final AiCostService costs;
    private final Clock clock;

    BillingAccounts(BillingAccountStore accounts, BillingProperties properties, AiCostService costs, Clock clock) {
        this.accounts = accounts;
        this.properties = properties;
        this.costs = costs;
        this.clock = clock;
    }

    /** Konto der Person, bei Bedarf neu angelegt (in der laufenden Transaktion). */
    Account ensure(UUID ownerId) {
        if (accounts.create(UUID.randomUUID(), ownerId, clock.instant()) && !properties.passThroughDefault()) {
            accounts.openExemption(ownerId, today(ownerId), clock.instant());
        }
        return accounts.lock(ownerId).orElseThrow();
    }

    /** Heute in der Zeitzone der Person. */
    LocalDate today(UUID ownerId) {
        return LocalDate.ofInstant(clock.instant(), zone(ownerId));
    }

    ZoneId zone(UUID ownerId) {
        return costs.zoneOf(ownerId);
    }

    /** Werden die Kosten der Person am Tag weitergegeben? Ohne Konto gilt der Standard für neue Mitglieder. */
    boolean passThrough(UUID ownerId, LocalDate day, boolean hasAccount) {
        if (!hasAccount) {
            return properties.passThroughDefault();
        }
        return passThrough(accounts.exemptions(ownerId), day);
    }

    static boolean passThrough(List<Exemption> exemptions, LocalDate day) {
        return exemptions.stream().noneMatch(exemption -> exemption.covers(day));
    }

    /** Beginn des offenen Zeitraums ohne Weitergabe, sonst {@code null}. */
    static LocalDate exemptSince(List<Exemption> exemptions, LocalDate today) {
        return exemptions.stream().filter(exemption -> exemption.covers(today)).map(Exemption::startsOn).findFirst().orElse(null);
    }
}
