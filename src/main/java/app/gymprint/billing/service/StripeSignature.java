package app.gymprint.billing.service;

import java.nio.charset.StandardCharsets;
import java.security.InvalidKeyException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * Prüfung der Signatur eines Stripe-Webhooks (#255): Kopfzeile {@code Stripe-Signature: t=<Sekunden>,v1=<hex>}, HMAC-SHA256
 * über {@code <t>.<Rumpf>} mit dem Webhook-Geheimnis, Vergleich in konstanter Zeit, Zeitstempel höchstens
 * {@link #TOLERANCE} alt (gegen Wiederholung).
 */
public final class StripeSignature {

    /** Wie die offiziellen Bibliotheken. */
    public static final Duration TOLERANCE = Duration.ofMinutes(5);

    private StripeSignature() {}

    /** Gültig für Rumpf und Geheimnis zur Zeit {@code now}. */
    public static boolean valid(String header, byte[] payload, String secret, Instant now) {
        if (header == null || secret == null || secret.isBlank() || payload == null) {
            return false;
        }
        Long timestamp = null;
        List<String> signatures = new ArrayList<>();
        for (String part : header.split(",")) {
            int eq = part.indexOf('=');
            if (eq < 0) {
                continue;
            }
            String key = part.substring(0, eq).strip();
            String value = part.substring(eq + 1).strip();
            if ("t".equals(key)) {
                try {
                    timestamp = Long.parseLong(value);
                } catch (NumberFormatException e) {
                    return false;
                }
            } else if ("v1".equals(key)) {
                signatures.add(value);
            }
        }
        if (timestamp == null || signatures.isEmpty()) {
            return false;
        }
        if (Duration.between(Instant.ofEpochSecond(timestamp), now).abs().compareTo(TOLERANCE) > 0) {
            return false;
        }
        byte[] expected = sign(timestamp, payload, secret);
        for (String signature : signatures) {
            byte[] given;
            try {
                given = HexFormat.of().parseHex(signature);
            } catch (IllegalArgumentException e) {
                continue;
            }
            if (MessageDigest.isEqual(expected, given)) {
                return true;
            }
        }
        return false;
    }

    /** Kopfzeile für Tests und den Fake. */
    public static String header(long timestamp, byte[] payload, String secret) {
        return "t=" + timestamp + ",v1=" + HexFormat.of().formatHex(sign(timestamp, payload, secret));
    }

    private static byte[] sign(long timestamp, byte[] payload, String secret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            mac.update((timestamp + ".").getBytes(StandardCharsets.UTF_8));
            return mac.doFinal(payload);
        } catch (NoSuchAlgorithmException | InvalidKeyException e) {
            throw new IllegalStateException(e);
        }
    }
}
