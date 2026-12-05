package app.gymprint.billing.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import org.junit.jupiter.api.Test;

/** Signatur der Webhooks (#255): gültig, falsches Geheimnis, veränderter Rumpf, zu alt, kaputte Kopfzeile. */
class StripeSignatureTest {

    private static final byte[] BODY = "{\"id\":\"evt_1\"}".getBytes(StandardCharsets.UTF_8);
    private static final Instant NOW = Instant.parse("2026-12-05T12:00:00Z");

    @Test
    void acceptsOnlyTheRightSecretBodyAndTime() {
        String header = StripeSignature.header(NOW.getEpochSecond(), BODY, "whsec_test");
        assertThat(StripeSignature.valid(header, BODY, "whsec_test", NOW)).isTrue();
        assertThat(StripeSignature.valid(header, BODY, "whsec_other", NOW)).isFalse();
        assertThat(StripeSignature.valid(header, "{\"id\":\"evt_2\"}".getBytes(StandardCharsets.UTF_8), "whsec_test", NOW)).isFalse();
        assertThat(StripeSignature.valid(header, BODY, "whsec_test", NOW.plusSeconds(301))).isFalse();
        assertThat(StripeSignature.valid(null, BODY, "whsec_test", NOW)).isFalse();
        assertThat(StripeSignature.valid("t=abc,v1=00", BODY, "whsec_test", NOW)).isFalse();
        assertThat(StripeSignature.valid("t=" + NOW.getEpochSecond() + ",v1=zz", BODY, "whsec_test", NOW)).isFalse();
    }

    @Test
    void acceptsOneOfSeveralSignaturesDuringASecretRotation() {
        String header = StripeSignature.header(NOW.getEpochSecond(), BODY, "whsec_new") + ",v1=" + "ab".repeat(32);
        assertThat(StripeSignature.valid(header, BODY, "whsec_new", NOW)).isTrue();
    }
}
