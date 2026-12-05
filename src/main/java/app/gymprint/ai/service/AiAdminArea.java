package app.gymprint.ai.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Bereich „KI-Konfiguration“ der Administration (#96). Offene Punkte kommen nur aus der Abrechnung (#255,
 * {@link AiBillingGate#openItems()}): offene Rechnungen nach dem letzten Einzugsversuch und hängende Meldungen an Stripe.
 */
@Component
class AiAdminArea implements AdminArea {

    static final String KEY = "ai";

    private final ObjectProvider<AiBillingGate> billing;

    AiAdminArea(ObjectProvider<AiBillingGate> billing) {
        this.billing = billing;
    }

    @Override
    public String key() {
        return KEY;
    }

    @Override
    public long openItems() {
        AiBillingGate gate = billing.getIfAvailable();
        return gate == null ? 0 : gate.openItems();
    }
}
