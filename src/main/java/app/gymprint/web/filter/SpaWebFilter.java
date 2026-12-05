package app.gymprint.web.filter;

import app.gymprint.security.CspNonce;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Liefert {@code index.html} für die Startseite und alle Pfade der Angular-App (ohne Dateiendung, nicht API, nicht
 * Anmeldung, nicht Betrieb), damit der Angular-Router echte Pfade wie {@code /plans/42} bedienen kann. Dabei ersetzt
 * der Filter den Platzhalter {@link CspNonce#PLACEHOLDER} durch die Nonce der Anfrage (ADR 0006).
 */
public class SpaWebFilter extends OncePerRequestFilter {

    private static final List<String> SERVER_PREFIXES = List.of("/api", "/management", "/oauth2", "/login", "/logout", "/error");

    private static final String INDEX = "static/index.html";

    private volatile String indexHtml;

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        String html = isIndexRequest(request) || isAppRoute(request) ? indexHtml() : null;
        if (html == null) {
            chain.doFilter(request, response);
            return;
        }
        byte[] body = html.replace(CspNonce.PLACEHOLDER, CspNonce.of(request)).getBytes(StandardCharsets.UTF_8);
        response.setContentType(MediaType.TEXT_HTML_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        // Jede Antwort hat eine eigene Nonce; index.html darf deshalb nie aus einem Cache kommen
        response.setHeader(HttpHeaders.CACHE_CONTROL, CacheControl.noStore().getHeaderValue());
        response.setContentLength(body.length);
        response.getOutputStream().write(body);
    }

    static boolean isIndexRequest(HttpServletRequest request) {
        String path = path(request);
        return "GET".equals(request.getMethod()) && (path.isEmpty() || "/".equals(path) || "/index.html".equals(path));
    }

    static boolean isAppRoute(HttpServletRequest request) {
        if (!"GET".equals(request.getMethod())) {
            return false;
        }
        String path = path(request);
        if (path.isEmpty() || "/".equals(path) || path.contains(".")) {
            return false;
        }
        return SERVER_PREFIXES.stream().noneMatch(prefix -> path.equals(prefix) || path.startsWith(prefix + "/"));
    }

    private static String path(HttpServletRequest request) {
        return request.getRequestURI().substring(request.getContextPath().length());
    }

    /** {@code index.html} aus dem Frontend-Build; {@code null}, wenn ohne Frontend gebaut wurde. */
    private String indexHtml() throws IOException {
        String cached = indexHtml;
        if (cached == null) {
            ClassPathResource resource = new ClassPathResource(INDEX);
            if (!resource.exists()) {
                return null;
            }
            try (InputStream in = resource.getInputStream()) {
                cached = new String(in.readAllBytes(), StandardCharsets.UTF_8);
            }
            indexHtml = cached;
        }
        return cached;
    }
}
