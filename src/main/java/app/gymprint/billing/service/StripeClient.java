package app.gymprint.billing.service;

import app.gymprint.net.OutboundHttp;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Schmale Anbindung an die Stripe-API (#255, ADR 0112): nur die Aufrufe, die Gymprint braucht, als Formular-POST über
 * {@link OutboundHttp#external()} (ausgehender Proxy, Freigabe {@code api.stripe.com}). Kein SDK: Das offizielle
 * {@code stripe-java} bringt eigene HTTP- und JSON-Schichten mit, die am Proxy vorbei bauen würden, und deckt hunderte
 * Ressourcen ab, von denen hier zehn gebraucht werden. Die API-Version ist fest ({@link #API_VERSION}), damit Felder
 * nicht unbemerkt wandern; der Webhook-Endpunkt in Stripe muss dieselbe Version haben.
 *
 * <p>An Stripe gehen nur E-Mail, Kundennummer, Beträge und feste Texte, nie Inhalte, Zwecke oder Trainingsdaten
 * (TNFA-05). Schreibende Aufrufe tragen einen Idempotenzschlüssel, damit eine Wiederholung nichts doppelt anlegt.
 */
@Component
public class StripeClient {

    /** Fest eingestellte API-Version (Ereignisse des Webhooks in derselben Version). */
    public static final String API_VERSION = "2025-03-31.basil";

    private final BillingProperties properties;
    private final JsonMapper json;
    private final HttpClient http;

    StripeClient(BillingProperties properties, JsonMapper json) {
        this.properties = properties;
        this.json = json;
        this.http = OutboundHttp.external().connectTimeout(properties.connectTimeout()).build();
    }

    /** Neuer Kunde nur mit E-Mail und der Nummer des Abrechnungskontos (keine Profil-ID). */
    public String createCustomer(String email, String accountId) {
        Map<String, String> form = new LinkedHashMap<>();
        if (email != null && !email.isBlank()) {
            form.put("email", email);
        }
        form.put("metadata[gymprint_account]", accountId);
        return post("/v1/customers", form, "customer-" + accountId).path("id").asString();
    }

    /** Checkout im Modus „setup“: Zahlungsmittel hinterlegen, nichts einziehen; liefert die Adresse der Seite. */
    public String createSetupCheckout(String customerId, String accountId, String successUrl, String cancelUrl) {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("mode", "setup");
        form.put("customer", customerId);
        form.put("client_reference_id", accountId);
        form.put("currency", properties.currency().toLowerCase(java.util.Locale.ROOT));
        form.put("success_url", successUrl);
        form.put("cancel_url", cancelUrl);
        List<String> types = properties.paymentMethodTypes();
        for (int i = 0; i < types.size(); i++) {
            form.put("payment_method_types[" + i + "]", types.get(i));
        }
        return post("/v1/checkout/sessions", form, null).path("url").asString();
    }

    /** Customer Portal (Zahlungsmittel ändern, Quittungen); liefert die Adresse der Seite. */
    public String createPortalSession(String customerId, String returnUrl) {
        return post("/v1/billing_portal/sessions", Map.of("customer", customerId, "return_url", returnUrl), null).path("url").asString();
    }

    /** Zahlungsmittel eines abgeschlossenen SetupIntents. */
    public String setupIntentPaymentMethod(String setupIntentId) {
        return get("/v1/setup_intents/" + encode(setupIntentId), Map.of()).path("payment_method").asString();
    }

    /** Zahlungsmittel als Standard für Rechnungen des Kunden. */
    public void setDefaultPaymentMethod(String customerId, String paymentMethodId) {
        post(
            "/v1/customers/" + encode(customerId),
            Map.of("invoice_settings[default_payment_method]", paymentMethodId),
            "default-pm-" + customerId + "-" + paymentMethodId
        );
    }

    /** Abo mit dem nutzungsbasierten Preis, Abrechnung zum Monatsersten; liefert die Abo-ID. */
    public String createSubscription(String customerId, String idempotencyKey) {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("customer", customerId);
        form.put("items[0][price]", properties.priceId());
        form.put("billing_cycle_anchor_config[day_of_month]", "1");
        form.put("proration_behavior", "none");
        return post("/v1/subscriptions", form, idempotencyKey).path("id").asString();
    }

    /** Abo sofort beenden und den bis dahin gemeldeten Verbrauch noch abrechnen (Kontolöschung). */
    public void cancelSubscription(String subscriptionId) {
        send(
            HttpRequest
                .newBuilder(uri("/v1/subscriptions/" + encode(subscriptionId), Map.of("invoice_now", "true", "prorate", "false")))
                .DELETE(),
            null,
            "DELETE /v1/subscriptions"
        );
    }

    /** Verbrauch in Cent als Meter-Event; {@code identifier} zählt Stripe nur einmal. */
    public void meterEvent(String customerId, long cents, String identifier, Instant timestamp) {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("event_name", properties.meterEventName());
        form.put("payload[stripe_customer_id]", customerId);
        form.put("payload[value]", Long.toString(cents));
        form.put("identifier", identifier);
        form.put("timestamp", Long.toString(timestamp.getEpochSecond()));
        post("/v1/billing/meter_events", form, "meter-" + identifier);
    }

    /** Art des Standard-Zahlungsmittels ({@code card}, {@code sepa_debit}, {@code paypal}); leer ohne. */
    public Optional<String> defaultPaymentMethodType(String customerId) {
        JsonNode customer = get("/v1/customers/" + encode(customerId), Map.of("expand[]", "invoice_settings.default_payment_method"));
        JsonNode type = customer.path("invoice_settings").path("default_payment_method").path("type");
        return type.isMissingNode() || type.isNull() ? Optional.empty() : Optional.of(type.asString());
    }

    /**
     * Rechnungsposition in Cent (negativ = Gutschrift). Mit {@code invoiceId} auf dieser Rechnung (Entwurf), ohne als
     * offene Position für die nächste Rechnung des Kunden.
     */
    public void addInvoiceItem(String customerId, String invoiceId, long cents, String description, String idempotencyKey) {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("customer", customerId);
        if (invoiceId != null) {
            form.put("invoice", invoiceId);
        }
        form.put("amount", Long.toString(cents));
        form.put("currency", properties.currency().toLowerCase(java.util.Locale.ROOT));
        form.put("description", description);
        post("/v1/invoiceitems", form, idempotencyKey);
    }

    /**
     * Tatsächliche Gebühr einer bezahlten Rechnung in Cent aus der Balance Transaction der Zahlung; leer, wenn Stripe
     * keine kennt (z. B. PayPal mit Auszahlung an PayPal).
     */
    public Optional<Long> paidInvoiceFee(String invoiceId) {
        JsonNode invoice = get("/v1/invoices/" + encode(invoiceId), Map.of("expand[]", "payments"));
        long fee = 0;
        boolean found = false;
        for (JsonNode payment : invoice.path("payments").path("data")) {
            JsonNode inner = payment.path("payment");
            if (!"paid".equals(payment.path("status").asString()) || !"payment_intent".equals(inner.path("type").asString())) {
                continue;
            }
            String intent = inner.path("payment_intent").isObject() ? inner.path("payment_intent").path("id").asString() : inner.path("payment_intent").asString();
            JsonNode transaction = get("/v1/payment_intents/" + encode(intent), Map.of("expand[]", "latest_charge.balance_transaction"))
                .path("latest_charge")
                .path("balance_transaction");
            if (transaction.isObject() && transaction.has("fee")) {
                fee += transaction.path("fee").asLong();
                found = true;
            }
        }
        return found ? Optional.of(fee) : Optional.empty();
    }

    private JsonNode get(String path, Map<String, String> query) {
        return send(HttpRequest.newBuilder(uri(path, query)).GET(), null, "GET " + path.replaceAll("/(cus|sub|in|seti|pi)_[^/]+", "/{id}"));
    }

    private JsonNode post(String path, Map<String, String> form, String idempotencyKey) {
        HttpRequest.Builder request = HttpRequest
            .newBuilder(uri(path, Map.of()))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(formBody(form)));
        return send(request, idempotencyKey, "POST " + path.replaceAll("/(cus|sub|in|seti|pi)_[^/]+", "/{id}"));
    }

    private JsonNode send(HttpRequest.Builder request, String idempotencyKey, String label) {
        if (!properties.configured()) {
            throw new StripeException(0, "Stripe nicht eingerichtet: " + label, null);
        }
        request.timeout(properties.readTimeout()).header("Authorization", "Bearer " + properties.secretKey()).header("Stripe-Version", API_VERSION);
        if (idempotencyKey != null) {
            request.header("Idempotency-Key", idempotencyKey);
        }
        HttpResponse<String> response;
        try {
            response = http.send(request.build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new StripeException(0, "Stripe nicht erreichbar: " + label, null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new StripeException(0, "Stripe unterbrochen: " + label, null);
        }
        if (response.statusCode() / 100 != 2) {
            throw new StripeException(response.statusCode(), "Stripe " + response.statusCode() + ": " + label, null);
        }
        return json.readTree(response.body());
    }

    private URI uri(String path, Map<String, String> query) {
        String base = properties.apiUrl().toString().replaceAll("/+$", "");
        return URI.create(base + path + (query.isEmpty() ? "" : "?" + formBody(query)));
    }

    static String formBody(Map<String, String> form) {
        return form.entrySet().stream().map(e -> encode(e.getKey()) + "=" + encode(e.getValue())).collect(Collectors.joining("&"));
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
