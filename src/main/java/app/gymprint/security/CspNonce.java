package app.gymprint.security;

import jakarta.servlet.http.HttpServletRequest;
import java.security.SecureRandom;
import java.util.Base64;

/**
 * Nonce je Anfrage für die Content Security Policy. Angular übernimmt sie über {@code ngCspNonce} am Wurzelelement
 * für die Stile seiner Komponenten; so braucht {@code style-src} kein {@code 'unsafe-inline'} (ADR 0006).
 */
public final class CspNonce {

    /** Platzhalter in {@code index.html}, den der Server je Anfrage ersetzt. */
    public static final String PLACEHOLDER = "__CSP_NONCE__";

    private static final String ATTRIBUTE = CspNonce.class.getName();
    private static final SecureRandom RANDOM = new SecureRandom();

    private CspNonce() {}

    /** Liefert die Nonce der Anfrage und legt sie beim ersten Aufruf an. */
    public static String of(HttpServletRequest request) {
        Object existing = request.getAttribute(ATTRIBUTE);
        if (existing instanceof String nonce) {
            return nonce;
        }
        byte[] bytes = new byte[18];
        RANDOM.nextBytes(bytes);
        String nonce = Base64.getEncoder().encodeToString(bytes);
        request.setAttribute(ATTRIBUTE, nonce);
        return nonce;
    }
}
