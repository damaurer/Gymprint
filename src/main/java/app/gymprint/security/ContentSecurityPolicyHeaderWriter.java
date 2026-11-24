package app.gymprint.security;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.header.HeaderWriter;

/**
 * Content Security Policy mit Nonce je Anfrage (ADR 0006). Keine Inline-Skripte; {@code 'wasm-unsafe-eval'} für die
 * Spracherkennung im Browser (E-46). COOP/COEP folgen erst, wenn #40 sie für WASM-Threads verlangt.
 */
public class ContentSecurityPolicyHeaderWriter implements HeaderWriter {

    static final String HEADER = "Content-Security-Policy";

    @Override
    public void writeHeaders(HttpServletRequest request, HttpServletResponse response) {
        if (!response.containsHeader(HEADER)) {
            response.setHeader(HEADER, policy(CspNonce.of(request)));
        }
    }

    public static String policy(String nonce) {
        return String.join(
            "; ",
            "default-src 'self'",
            "script-src 'self' 'wasm-unsafe-eval'",
            "style-src 'self' 'nonce-" + nonce + "'",
            "img-src 'self' data: blob:",
            "font-src 'self'",
            "worker-src 'self' blob:",
            "connect-src 'self'",
            "manifest-src 'self'",
            "object-src 'none'",
            "base-uri 'self'",
            "frame-ancestors 'none'"
        );
    }
}
