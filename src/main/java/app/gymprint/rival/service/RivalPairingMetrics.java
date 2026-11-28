package app.gymprint.rival.service;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Kennzahlen der Kopplung (#116) ohne Personenbezug: {@code gymprint.rival.pairing} mit {@code outcome}
 * {@code started} (Anzeige begonnen), {@code redeemed} ({@code via} {@code qr}/{@code code}), {@code connected};
 * {@code gymprint.rival.pairing.failed} ({@code reason} {@code expired}, {@code deadline}, {@code unavailable}, {@code limit},
 * {@code already_connected}, {@code declined}); {@code gymprint.rival.pairing.code_failures} zählt Fehlversuche beim
 * Zahlencode, {@code gymprint.rival.pairing.code_rate_limited} abgewiesene Versuche über der Grenze.
 */
@Component
class RivalPairingMetrics {

    private static final String PAIRING = "gymprint.rival.pairing";

    private final ObjectProvider<MeterRegistry> meters;

    RivalPairingMetrics(ObjectProvider<MeterRegistry> meters) {
        this.meters = meters;
    }

    void started() {
        counter(PAIRING, "outcome", "started", "via", "-");
    }

    void redeemed(boolean byCode) {
        counter(PAIRING, "outcome", "redeemed", "via", byCode ? "code" : "qr");
    }

    void connected() {
        counter(PAIRING, "outcome", "connected", "via", "-");
    }

    void failed(String reason) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder(PAIRING + ".failed").description("Gescheiterte Kopplungen je Grund").tag("reason", reason).register(registry).increment();
        }
    }

    void codeFailure() {
        counter(PAIRING + ".code_failures", null, null, null, null);
    }

    void codeRateLimited() {
        counter(PAIRING + ".code_rate_limited", null, null, null, null);
    }

    private void counter(String name, String tag, String value, String tag2, String value2) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry == null) {
            return;
        }
        Counter.Builder builder = Counter.builder(name).description("Kopplung im Kontrahenten-Modus");
        if (tag != null) {
            builder.tag(tag, value).tag(tag2, value2);
        }
        builder.register(registry).increment();
    }
}
