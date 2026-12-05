package app.gymprint.billing.service;

import app.gymprint.billing.repository.BillingRecordStore;
import app.gymprint.billing.repository.StripeEventStore;
import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Aufbewahrung der Abrechnung (#255, docs/03 B8): Nummern verarbeiteter Webhooks 30 Tage (länger wiederholt Stripe
 * nicht), Meldungen je Tag und Rechnungen 25 Monate wie die KI-Kosten (ADR 0110). Offene Meldungen bleiben.
 */
@Configuration(proxyBeanMethods = false)
class BillingRetention {

    @Bean
    RetentionPolicy stripeWebhookEventsRetention(BillingProperties properties, StripeEventStore events) {
        return RetentionPolicy.daily("billing-webhook-events", properties.webhookRetention(), (before, now) ->
            RetentionBatches.repeat(limit -> events.deleteOlderThan(before, limit))
        );
    }

    @Bean
    RetentionPolicy billingRecordsRetention(BillingProperties properties, BillingRecordStore records) {
        return RetentionPolicy.daily("billing-records", properties.recordsRetention(), (before, now) -> {
            LocalDate day = LocalDate.ofInstant(before, ZoneOffset.UTC);
            return (
                RetentionBatches.repeat(limit -> records.deleteReportsBefore(day, limit)) +
                RetentionBatches.repeat(limit -> records.deleteInvoicesBefore(before, limit))
            );
        });
    }
}
