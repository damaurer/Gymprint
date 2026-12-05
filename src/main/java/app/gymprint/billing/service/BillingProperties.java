package app.gymprint.billing.service;

import app.gymprint.billing.domain.PaymentKind;
import java.math.BigDecimal;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.util.StringUtils;

/**
 * Abrechnung über Stripe (#255, ADR 0112). Ohne {@code enabled} gibt es weder Sperre noch Meldung; Schlüssel und
 * Webhook-Geheimnis kommen nur aus dem Geheimnisspeicher ({@code GYMPRINT_STRIPE_SECRET_KEY},
 * {@code GYMPRINT_STRIPE_WEBHOOK_SECRET}). Gebührensätze je Zahlungsart in Prozent und Euro stehen hier, nicht im Code.
 *
 * @param enabled Abrechnung an; aus = KI-Trainer ohne Zahlungsmittel nutzbar (wie vor #255)
 * @param apiUrl Adresse der Stripe-API (Tests: Fake)
 * @param secretKey geheimer Schlüssel (Testmodus {@code sk_test_…}, Produktion {@code sk_live_…})
 * @param webhookSecret Signaturgeheimnis des Webhook-Endpunkts ({@code whsec_…})
 * @param priceId nutzungsbasierter Preis des Abos (1 Einheit = 1 Cent, an den Meter gebunden)
 * @param meterEventName Ereignisname des Meters in Stripe
 * @param currency Währung der Abrechnung (ISO 4217, Stripe klein)
 * @param paymentMethodTypes Zahlungsarten in Checkout
 * @param passThroughDefault Standard für neue Mitglieder: Kosten weitergeben ({@code true}) oder Betreiber trägt sie
 * @param minimumAmount Mindestbetrag einer Rechnung in Euro; darunter Übertrag in den nächsten Monat
 * @param maxDeferredMonths so oft in Folge höchstens übertragen, danach wird eingezogen
 * @param billingFeePercent Gebühr von Stripe Billing in Prozent des abgerechneten Betrags
 * @param fees Zahlungsgebühr je Art ({@code card}, {@code sepa-debit}, {@code paypal}; Prozent und fester Betrag in Euro)
 * @param termsVersion Fassung der Nutzungsvereinbarung zur Kostenumlage
 * @param baseUrl Adresse von Gymprint für die Rückkehr aus Checkout und Portal
 * @param ecbUrl Referenzkurse der EZB (90 Tage, XML)
 * @param lookbackDays so viele Tage zurück meldet der Lauf fehlende Tage nach (Stripe nimmt höchstens 35)
 * @param reportCron Takt der Meldungen (UTC, "-" schaltet ab)
 * @param webhookRetention Ereignis-IDs der Webhooks so lange (Idempotenz)
 * @param recordsRetention Meldungen und Rechnungen so lange
 */
@ConfigurationProperties(prefix = "gymprint.billing")
public record BillingProperties(
    @DefaultValue("false") boolean enabled,
    @DefaultValue("https://api.stripe.com") URI apiUrl,
    String secretKey,
    String webhookSecret,
    String priceId,
    @DefaultValue("gymprint_ai_cost") String meterEventName,
    @DefaultValue("EUR") String currency,
    @DefaultValue({ "card", "sepa_debit", "paypal" }) List<String> paymentMethodTypes,
    @DefaultValue("true") boolean passThroughDefault,
    @DefaultValue("5.00") BigDecimal minimumAmount,
    @DefaultValue("2") int maxDeferredMonths,
    @DefaultValue("0.7") BigDecimal billingFeePercent,
    Map<String, Fee> fees,
    @DefaultValue("1") int termsVersion,
    @DefaultValue("http://localhost:8080") String baseUrl,
    @DefaultValue("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml") URI ecbUrl,
    @DefaultValue("30") int lookbackDays,
    @DefaultValue("0 20 * * * *") String reportCron,
    @DefaultValue("5s") Duration connectTimeout,
    @DefaultValue("30s") Duration readTimeout,
    @DefaultValue("30d") Duration webhookRetention,
    @DefaultValue("P760D") Duration recordsRetention
) {
    public BillingProperties {
        Map<String, Fee> normalized = new java.util.HashMap<>();
        if (fees != null) {
            fees.forEach((kind, fee) -> normalized.put(kind.toLowerCase(java.util.Locale.ROOT).replace('-', '_'), fee));
        }
        fees = Map.copyOf(normalized);
        paymentMethodTypes = paymentMethodTypes == null ? List.of() : List.copyOf(paymentMethodTypes);
        baseUrl = baseUrl == null ? "" : baseUrl.replaceAll("/+$", "");
    }

    /** Gebühr einer Zahlungsart: {@code percent} Prozent plus {@code fixed} Euro je Zahlung. */
    public record Fee(BigDecimal percent, BigDecimal fixed) {
        public Fee {
            percent = percent == null ? BigDecimal.ZERO : percent;
            fixed = fixed == null ? BigDecimal.ZERO : fixed;
        }
    }

    /** Gebühr der Art; ohne Eintrag die der Karte, sonst keine. */
    public Fee fee(PaymentKind kind) {
        Fee fee = fees.get(kind.wire());
        if (fee == null) {
            fee = fees.get(PaymentKind.CARD.wire());
        }
        return fee == null ? new Fee(BigDecimal.ZERO, BigDecimal.ZERO) : fee;
    }

    /** Schlüssel für die Stripe-API vorhanden. */
    public boolean configured() {
        return StringUtils.hasText(secretKey) && StringUtils.hasText(priceId);
    }

    /** Mindestbetrag in Cent. */
    public long minimumCents() {
        return minimumAmount == null ? 0 : minimumAmount.movePointRight(2).longValue();
    }
}
