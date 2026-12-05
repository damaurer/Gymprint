package app.gymprint.billing.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.billing.domain.BillingStatus;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingAccountStore.Exemption;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Abrechnung aus Sicht der Person (#255, ADR 0112, FA-AI-20): Zustand für „Verbrauch“, Zahlungsmittel hinterlegen
 * (Stripe Checkout im Modus „setup“ nach Bestätigung der Nutzungsvereinbarung) und Zahlungen verwalten (Customer Portal).
 * Gymprint sieht nie Karten- oder Kontodaten; die Seiten hostet Stripe.
 */
@Service
public class BillingService {

    private static final Logger LOG = LoggerFactory.getLogger(BillingService.class);

    /** Rückkehr aus Checkout und Portal. */
    static final String RETURN_PATH = "/settings/ai-usage";

    private final BillingProperties properties;
    private final BillingAccountStore accounts;
    private final BillingAccounts rules;
    private final StripeClient stripe;
    private final UserProfileService profiles;
    private final Clock clock;

    BillingService(
        BillingProperties properties,
        BillingAccountStore accounts,
        BillingAccounts rules,
        StripeClient stripe,
        UserProfileService profiles,
        Clock clock
    ) {
        this.properties = properties;
        this.accounts = accounts;
        this.rules = rules;
        this.stripe = stripe;
        this.profiles = profiles;
        this.clock = clock;
    }

    /**
     * Zustand für die Person.
     *
     * @param enabled Abrechnung an; aus = kein Abschnitt in den Einstellungen
     * @param passThrough Kosten werden heute weitergegeben; {@code false} = „Kosten übernimmt der Betreiber“
     * @param status {@code none}, {@code active}, {@code overdue} oder {@code canceled}
     * @param termsVersion aktuelle Fassung der Nutzungsvereinbarung
     * @param termsAccepted die Person hat die aktuelle Fassung bestätigt
     * @param minimumCents Mindestbetrag einer Abbuchung in Cent
     */
    public record Status(
        boolean enabled,
        boolean passThrough,
        String status,
        int termsVersion,
        boolean termsAccepted,
        Instant lastPaidAt,
        Long lastPaidCents,
        long openCents,
        long minimumCents,
        String currency
    ) {}

    @Transactional(readOnly = true)
    public Status status(UUID ownerId) {
        Optional<Account> account = accounts.find(ownerId);
        boolean passThrough = rules.passThrough(ownerId, rules.today(ownerId), account.isPresent());
        return new Status(
            properties.enabled(),
            passThrough,
            account.map(Account::status).orElse(BillingStatus.NONE).wire(),
            properties.termsVersion(),
            account.map(Account::termsVersion).filter(v -> v == properties.termsVersion()).isPresent(),
            account.map(Account::lastPaidAt).orElse(null),
            account.map(Account::lastPaidCents).orElse(null),
            account.map(Account::openCents).orElse(0L),
            properties.minimumCents(),
            properties.currency()
        );
    }

    /**
     * Startet Stripe Checkout zum Hinterlegen eines Zahlungsmittels; liefert die Adresse der Seite. Die Person bestätigt
     * dabei die aktuelle Fassung der Nutzungsvereinbarung.
     */
    @Transactional
    public String checkout(UUID ownerId, int termsVersion) {
        requireEnabled();
        if (termsVersion != properties.termsVersion()) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("billing-terms-outdated"), "error.billing.termsOutdated");
        }
        Account account = rules.ensure(ownerId);
        if (!BillingAccounts.passThrough(accounts.exemptions(ownerId), rules.today(ownerId))) {
            throw new GymprintException(HttpStatus.CONFLICT, ProblemTypes.type("billing-not-needed"), "error.billing.notNeeded");
        }
        Instant now = clock.instant();
        accounts.acceptTerms(ownerId, termsVersion, now);
        String customer = account.customerId();
        try {
            if (customer == null) {
                customer = stripe.createCustomer(profiles.get(ownerId).getEmail(), account.id().toString());
                accounts.setCustomer(ownerId, customer, now);
            }
            String back = properties.baseUrl() + RETURN_PATH;
            return stripe.createSetupCheckout(customer, account.id().toString(), back + "?billing=done", back + "?billing=canceled");
        } catch (StripeException e) {
            LOG.warn("Checkout nicht gestartet: {}", e.getMessage());
            throw new BillingUnavailableException();
        }
    }

    /** Customer Portal: Zahlungsmittel ändern, Quittungen; liefert die Adresse der Seite. */
    @Transactional(readOnly = true)
    public String portal(UUID ownerId) {
        requireEnabled();
        String customer = accounts.find(ownerId).map(Account::customerId).orElse(null);
        if (customer == null) {
            throw new GymprintException(HttpStatus.CONFLICT, ProblemTypes.type("billing-no-customer"), "error.billing.noCustomer");
        }
        try {
            return stripe.createPortalSession(customer, properties.baseUrl() + RETURN_PATH);
        } catch (StripeException e) {
            LOG.warn("Portal nicht gestartet: {}", e.getMessage());
            throw new BillingUnavailableException();
        }
    }

    /** Zeiträume der Person ohne Weitergabe (Administration und Export). */
    @Transactional(readOnly = true)
    public List<Exemption> exemptions(UUID ownerId) {
        return accounts.exemptions(ownerId);
    }

    /** Heute in der Zone der Person. */
    public LocalDate today(UUID ownerId) {
        return rules.today(ownerId);
    }

    private void requireEnabled() {
        if (!properties.enabled() || !properties.configured()) {
            throw new BillingUnavailableException();
        }
    }
}
