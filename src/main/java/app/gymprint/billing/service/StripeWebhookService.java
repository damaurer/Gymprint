package app.gymprint.billing.service;

import app.gymprint.billing.domain.BillingStatus;
import app.gymprint.billing.domain.PaymentKind;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingRecordStore;
import app.gymprint.billing.repository.BillingRecordStore.Invoice;
import app.gymprint.billing.repository.StripeEventStore;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Webhooks von Stripe (#255, ADR 0112). Signatur mit dem Webhook-Geheimnis geprüft ({@link StripeSignature}), jedes
 * Ereignis genau einmal ({@code billing_webhook_event}, in derselben Transaktion wie die Wirkung; ein Fehler rollt
 * beides zurück und Stripe wiederholt). Verarbeitet:
 *
 * <ul>
 *   <li>{@code checkout.session.completed}: Zahlungsmittel als Standard setzen, Abo mit nutzungsbasiertem Preis anlegen.
 *   <li>{@code invoice.created}: Rechnung im Entwurf. KI-Kosten = Zwischensumme (Verbrauch, Übertrag, Ausgleich); darauf
 *       die hochgerechnete Zahlungsgebühr als eigene Position ({@link BillingFees}). Unter dem Mindestbetrag wird der
 *       Betrag auf die nächste Rechnung übertragen, höchstens {@code max-deferred-months} Mal in Folge.
 *   <li>{@code invoice.paid}: tatsächliche Gebühr aus der Balance Transaction plus Billing-Gebühr; die Abweichung zur
 *       berechneten geht als Ausgleich in die nächste Rechnung. Eine Sperre wegen offener Rechnung endet.
 *   <li>{@code invoice.payment_failed}: nach dem letzten Versuch ({@code next_payment_attempt} leer) Sperre.
 *   <li>{@code customer.subscription.deleted}: Abo beendet.
 * </ul>
 */
@Service
public class StripeWebhookService {

    private static final Logger LOG = LoggerFactory.getLogger(StripeWebhookService.class);

    static final String FEE_TEXT = "Zahlungsgebühr";
    static final String DEFER_OUT_TEXT = "Übertrag in den nächsten Monat (unter dem Mindestbetrag)";
    static final String DEFER_IN_TEXT = "Übertrag aus dem Vormonat";
    static final String ADJUST_TEXT = "Ausgleich Zahlungsgebühr";

    private final BillingProperties properties;
    private final BillingAccountStore accounts;
    private final BillingRecordStore records;
    private final StripeEventStore events;
    private final BillingAccounts rules;
    private final StripeClient stripe;
    private final JsonMapper json;
    private final Clock clock;

    StripeWebhookService(
        BillingProperties properties,
        BillingAccountStore accounts,
        BillingRecordStore records,
        StripeEventStore events,
        BillingAccounts rules,
        StripeClient stripe,
        JsonMapper json,
        Clock clock
    ) {
        this.properties = properties;
        this.accounts = accounts;
        this.records = records;
        this.events = events;
        this.rules = rules;
        this.stripe = stripe;
        this.json = json;
        this.clock = clock;
    }

    /** Prüft und verarbeitet ein Ereignis; ungültige Signatur = 400, ohne Geheimnis = 503. */
    @Transactional
    public void handle(byte[] payload, String signature) {
        if (!properties.enabled() || properties.webhookSecret() == null || properties.webhookSecret().isBlank()) {
            throw new BillingUnavailableException();
        }
        if (!StripeSignature.valid(signature, payload, properties.webhookSecret(), clock.instant())) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("billing-signature"), "error.billing.signature");
        }
        JsonNode event;
        try {
            event = json.readTree(payload);
        } catch (RuntimeException e) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.BAD_REQUEST, "error.billing.signature");
        }
        String id = event.path("id").asString();
        String type = event.path("type").asString();
        if (id.isBlank() || !events.claim(id, type, clock.instant())) {
            return;
        }
        JsonNode object = event.path("data").path("object");
        switch (type) {
            case "checkout.session.completed" -> checkoutCompleted(object, id);
            case "invoice.created" -> invoiceCreated(object);
            case "invoice.paid" -> invoicePaid(object);
            case "invoice.payment_failed" -> paymentFailed(object);
            case "customer.subscription.deleted" -> subscriptionDeleted(object);
            default -> {
                // andere Ereignisse sind nicht abonniert; nur als verarbeitet merken
            }
        }
    }

    private void checkoutCompleted(JsonNode session, String eventId) {
        if (!"setup".equals(session.path("mode").asString())) {
            return;
        }
        String customer = session.path("customer").asString();
        Optional<Account> found = accounts.findByCustomer(customer);
        if (found.isEmpty()) {
            LOG.warn("Checkout ohne bekanntes Abrechnungskonto");
            return;
        }
        Account account = accounts.lock(found.get().ownerId()).orElseThrow();
        String setupIntent = session.path("setup_intent").asString();
        if (!setupIntent.isBlank()) {
            String paymentMethod = stripe.setupIntentPaymentMethod(setupIntent);
            if (!paymentMethod.isBlank()) {
                stripe.setDefaultPaymentMethod(customer, paymentMethod);
            }
        }
        Instant now = clock.instant();
        if (account.subscriptionId() == null) {
            String subscription = stripe.createSubscription(customer, "subscription-" + account.id() + "-" + eventId);
            accounts.activate(account.ownerId(), subscription, rules.today(account.ownerId()), now);
        } else if (account.status() == BillingStatus.NONE || account.status() == BillingStatus.CANCELED) {
            accounts.activate(account.ownerId(), account.subscriptionId(), null, now);
        }
    }

    private void invoiceCreated(JsonNode invoice) {
        String id = invoice.path("id").asString();
        String customer = invoice.path("customer").asString();
        if (!"draft".equals(invoice.path("status").asString()) || records.invoice(id).isPresent()) {
            return;
        }
        long subtotal = invoice.path("subtotal").asLong();
        Optional<Account> found = accounts.findByCustomer(customer);
        Account account = found.flatMap(a -> accounts.lock(a.ownerId())).orElse(null);
        Instant now = clock.instant();
        if (subtotal <= 0) {
            if (account != null) {
                records.insertInvoice(new Invoice(id, account.ownerId(), subtotal, 0, null, "skipped", "draft", subtotal, null, null, now, null));
            }
            return;
        }
        PaymentKind kind = PaymentKind.ofStripe(stripe.defaultPaymentMethodType(customer).orElse(null));
        BillingProperties.Fee fee = properties.fee(kind);
        java.math.BigDecimal percent = fee.percent().add(properties.billingFeePercent());
        long fixed = BillingFees.cents(fee.fixed());
        long gross = BillingFees.gross(subtotal, percent, fixed);
        // Gelöschtes Konto (Schlussrechnung): kein Übertrag mehr
        if (account != null && gross < properties.minimumCents() && account.deferredMonths() < properties.maxDeferredMonths()) {
            stripe.addInvoiceItem(customer, id, -subtotal, DEFER_OUT_TEXT, "defer-out-" + id);
            stripe.addInvoiceItem(customer, null, subtotal, DEFER_IN_TEXT, "defer-in-" + id);
            accounts.setDeferredMonths(account.ownerId(), account.deferredMonths() + 1, now);
            records.insertInvoice(new Invoice(id, account.ownerId(), subtotal, 0, kind.wire(), "deferred", "draft", 0L, null, null, now, null));
            return;
        }
        long feeCents = gross - subtotal;
        if (feeCents > 0) {
            stripe.addInvoiceItem(customer, id, feeCents, FEE_TEXT, "fee-" + id);
        }
        if (account != null) {
            accounts.setDeferredMonths(account.ownerId(), 0, now);
            records.insertInvoice(new Invoice(id, account.ownerId(), subtotal, feeCents, kind.wire(), "charged", "draft", gross, null, null, now, null));
        }
    }

    private void invoicePaid(JsonNode invoice) {
        String id = invoice.path("id").asString();
        String customer = invoice.path("customer").asString();
        Optional<Account> found = accounts.findByCustomer(customer);
        if (found.isEmpty()) {
            return;
        }
        Account account = accounts.lock(found.get().ownerId()).orElseThrow();
        long paid = invoice.path("amount_paid").asLong();
        Instant now = clock.instant();
        Optional<Invoice> recorded = records.invoice(id);
        Long actualFee = null;
        Long adjustment = null;
        if (recorded.isPresent() && "charged".equals(recorded.get().outcome()) && paid > 0) {
            Optional<Long> paymentFee = stripe.paidInvoiceFee(id);
            if (paymentFee.isPresent()) {
                actualFee = paymentFee.get() + BillingFees.percentOf(paid, properties.billingFeePercent());
                adjustment = actualFee - recorded.get().feeCents();
                if (adjustment != 0) {
                    stripe.addInvoiceItem(customer, null, adjustment, ADJUST_TEXT, "adjust-" + id);
                }
            }
        }
        if (recorded.isPresent()) {
            records.invoicePaid(id, now, paid, actualFee, adjustment);
        }
        boolean otherOpen = records.countUnpaid(account.ownerId(), id) > 0;
        if (paid > 0) {
            accounts.paid(account.ownerId(), now, paid, now);
        }
        if (account.status() == BillingStatus.OVERDUE && !otherOpen) {
            accounts.setStatus(account.ownerId(), BillingStatus.ACTIVE, 0, now);
        }
        if (otherOpen) {
            accounts.setStatus(account.ownerId(), BillingStatus.OVERDUE, account.openCents(), now);
        }
    }

    private void paymentFailed(JsonNode invoice) {
        String id = invoice.path("id").asString();
        Optional<Account> found = accounts.findByCustomer(invoice.path("customer").asString());
        if (found.isEmpty()) {
            return;
        }
        Account account = accounts.lock(found.get().ownerId()).orElseThrow();
        JsonNode next = invoice.path("next_payment_attempt");
        boolean last = next.isMissingNode() || next.isNull();
        long remaining = invoice.path("amount_remaining").asLong();
        Instant now = clock.instant();
        if (records.invoice(id).isEmpty()) {
            records.insertInvoice(new Invoice(id, account.ownerId(), 0, 0, null, "charged", "draft", remaining, null, null, now, null));
        }
        records.invoiceStatus(id, last ? "overdue" : "failed", remaining);
        if (last && account.status() != BillingStatus.CANCELED) {
            accounts.setStatus(account.ownerId(), BillingStatus.OVERDUE, remaining, now);
            LOG.info("Abrechnung: Rechnung nach dem letzten Versuch offen, KI-Trainer der Person gesperrt");
        }
    }

    private void subscriptionDeleted(JsonNode subscription) {
        Optional<Account> found = accounts.findByCustomer(subscription.path("customer").asString());
        if (found.isPresent() && subscription.path("id").asString().equals(found.get().subscriptionId())) {
            accounts.cancel(found.get().ownerId(), clock.instant());
        }
    }
}
