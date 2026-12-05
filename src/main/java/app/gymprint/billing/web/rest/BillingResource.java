package app.gymprint.billing.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.billing.service.BillingService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Abrechnung der eigenen Person (#255, ADR 0112): Zustand, Zahlungsmittel bei Stripe hinterlegen (Checkout) und
 * Zahlungen verwalten (Customer Portal). Nur die eigenen Werte, Eigentümer aus dem Sicherheitskontext; die Antworten von
 * Checkout und Portal sind nur Adressen der Seiten bei Stripe.
 */
@RestController
@RequestMapping("/api/billing")
public class BillingResource {

    private final BillingService billing;
    private final CurrentUserService currentUser;

    public BillingResource(BillingService billing, CurrentUserService currentUser) {
        this.billing = billing;
        this.currentUser = currentUser;
    }

    /** Adresse einer Seite bei Stripe. */
    public record Redirect(String url) {}

    /** @param termsVersion bestätigte Fassung der Nutzungsvereinbarung zur Kostenumlage */
    public record CheckoutRequest(Integer termsVersion) {}

    @GetMapping
    public BillingService.Status status() {
        return billing.status(currentUser.ownerId());
    }

    @PostMapping("/checkout")
    @RateLimited(name = "billing-session", key = RateLimitKey.USER)
    public Redirect checkout(@RequestBody CheckoutRequest request) {
        return new Redirect(billing.checkout(currentUser.ownerId(), request.termsVersion() == null ? 0 : request.termsVersion()));
    }

    @PostMapping("/portal")
    @RateLimited(name = "billing-session", key = RateLimitKey.USER)
    public Redirect portal() {
        return new Redirect(billing.portal(currentUser.ownerId()));
    }
}
