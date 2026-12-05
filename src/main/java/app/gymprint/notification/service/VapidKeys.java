package app.gymprint.notification.service;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.Signature;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

/**
 * VAPID nach RFC 8292 (#91, ADR 0064): Schlüsselpaar aus der Konfiguration, signiertes JWT ({@code ES256}) je
 * Push-Dienst für den Kopf {@code Authorization: vapid t=…, k=…}. Ohne Schlüssel ist Web Push aus
 * ({@link #enabled()}), außer {@code gymprint.push.generate-keys} erzeugt eins (Entwicklung, Tests).
 *
 * <p>Schlüsselwechsel (docs/03 B9): Abonnements gelten für einen öffentlichen Schlüssel. Die App vergleicht ihn beim
 * Öffnen und abonniert neu; bis dahin lehnen die Push-Dienste die Zustellung ab.
 */
@Component
public class VapidKeys {

    private static final Logger LOG = LoggerFactory.getLogger(VapidKeys.class);
    /** Gültigkeit eines JWT; RFC 8292 erlaubt höchstens 24 Stunden. */
    private static final Duration TOKEN_LIFETIME = Duration.ofHours(12);
    /** Danach wird ein neues JWT signiert, damit keines kurz vor Ablauf unterwegs ist. */
    private static final Duration TOKEN_RENEWAL = Duration.ofHours(1);

    private final KeyPair keys;
    private final String publicKey;
    private final String subject;
    private final Clock clock;
    private final Map<String, Token> tokens = new ConcurrentHashMap<>();

    public VapidKeys(PushProperties properties, Clock clock) {
        this.clock = clock;
        this.subject = properties.subject();
        this.keys = load(properties);
        this.publicKey = keys == null ? null : EcKeys.base64Url(EcKeys.encode((ECPublicKey) keys.getPublic()));
    }

    /** Ob Web Push eingerichtet ist. */
    public boolean enabled() {
        return keys != null;
    }

    /** Öffentlicher Schlüssel als {@code applicationServerKey} für {@code PushManager.subscribe}; {@code null}, wenn aus. */
    public String publicKey() {
        return publicKey;
    }

    /** Kopf {@code Authorization} für einen Endpoint; das JWT gilt für dessen Ursprung ({@code aud}). */
    public String authorization(URI endpoint) {
        String audience = endpoint.getScheme() + "://" + endpoint.getRawAuthority();
        Instant now = clock.instant();
        Token token = tokens.compute(audience, (key, current) ->
            current != null && current.signedAt().plus(TOKEN_RENEWAL).isAfter(now) ? current : new Token(sign(key, now), now)
        );
        return "vapid t=" + token.jwt() + ", k=" + publicKey;
    }

    private String sign(String audience, Instant now) {
        String header = EcKeys.base64Url("{\"typ\":\"JWT\",\"alg\":\"ES256\"}".getBytes(StandardCharsets.UTF_8));
        String claims = EcKeys.base64Url(
            ("{\"aud\":\"" + json(audience) + "\",\"exp\":" + now.plus(TOKEN_LIFETIME).getEpochSecond() + ",\"sub\":\"" + json(subject) + "\"}").getBytes(
                StandardCharsets.UTF_8
            )
        );
        String input = header + "." + claims;
        try {
            // P1363: r || s mit je 32 Byte, wie JWS es verlangt (nicht DER)
            Signature signature = Signature.getInstance("SHA256withECDSAinP1363Format");
            signature.initSign((ECPrivateKey) keys.getPrivate());
            signature.update(input.getBytes(StandardCharsets.US_ASCII));
            return input + "." + EcKeys.base64Url(signature.sign());
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("VAPID-Signatur fehlgeschlagen", e);
        }
    }

    private static String json(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }

    private static KeyPair load(PushProperties properties) {
        if (StringUtils.hasText(properties.vapidPublicKey()) && StringUtils.hasText(properties.vapidPrivateKey())) {
            try {
                ECPublicKey publicKey = EcKeys.publicKey(EcKeys.decode(properties.vapidPublicKey()));
                ECPrivateKey privateKey = EcKeys.privateKey(EcKeys.decode(properties.vapidPrivateKey()));
                KeyPair pair = new KeyPair(publicKey, privateKey);
                verify(pair);
                return pair;
            } catch (GeneralSecurityException | IllegalArgumentException e) {
                throw new IllegalStateException("gymprint.push: VAPID-Schlüssel ungültig oder passen nicht zusammen", e);
            }
        }
        if (properties.generateKeys()) {
            LOG.warn("Web Push mit beim Start erzeugtem VAPID-Schlüssel (nur Entwicklung); Geräte abonnieren nach jedem Neustart neu");
            return EcKeys.generate();
        }
        LOG.info("Web Push aus: kein VAPID-Schlüssel konfiguriert (gymprint.push.vapid-public-key/-private-key)");
        return null;
    }

    /** Privater und öffentlicher Schlüssel gehören zusammen: eine Probesignatur muss sich prüfen lassen. */
    private static void verify(KeyPair pair) throws GeneralSecurityException {
        byte[] probe = "gymprint".getBytes(StandardCharsets.US_ASCII);
        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(pair.getPrivate());
        signer.update(probe);
        byte[] signed = signer.sign();
        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(probe);
        if (!verifier.verify(signed)) {
            throw new GeneralSecurityException("Schlüssel passen nicht zusammen");
        }
    }

    private record Token(String jwt, Instant signedAt) {}
}
