package app.gymprint.billing.web.rest;

import app.gymprint.billing.service.StripeWebhookService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Webhook-Endpunkt für Stripe (#255, ADR 0112). Unter {@code /api/public/**}: ohne Anmeldung und Einwilligung, ohne
 * CSRF-Token (SecurityConfiguration); geprüft wird allein die Signatur ({@code Stripe-Signature}). Der Rumpf erscheint
 * nie im Log.
 */
@RestController
public class StripeWebhookResource {

    public static final String PATH = "/api/public/billing/stripe/webhook";

    private final StripeWebhookService webhooks;

    public StripeWebhookResource(StripeWebhookService webhooks) {
        this.webhooks = webhooks;
    }

    @PostMapping(PATH)
    @RateLimited(name = "stripe-webhook", key = RateLimitKey.IP)
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void receive(@RequestBody byte[] payload, @RequestHeader(name = "Stripe-Signature", required = false) String signature) {
        webhooks.handle(payload, signature);
    }
}
