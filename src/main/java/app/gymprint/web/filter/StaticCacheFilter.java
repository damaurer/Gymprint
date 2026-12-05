package app.gymprint.web.filter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Cache-Header für die Dateien der App (#38, ADR 0013). Dateien mit Hash im Namen ändern nie ihren Inhalt und gelten
 * ein Jahr; alles andere (Service Worker, Manifest, Schriften, Übersetzungen, Symbole) prüft der Browser bei jedem
 * Abruf nach. {@code index.html} setzt {@link SpaWebFilter} ({@code no-store}, wegen der Nonce). Antworten des Servers
 * (API, Anmeldung, Betrieb) behalten die Vorgabe von Spring Security.
 */
public class StaticCacheFilter extends OncePerRequestFilter {

    /** Angular-Build mit {@code outputHashing: all}: {@code main-XI23RQDE.js}, {@code chunk-B2IMc-d-.js}, {@code media/…}. */
    private static final Pattern HASHED = Pattern.compile("^/(?:[\\w.-]+-[A-Za-z0-9_-]{8}\\.(?:js|css)|media/[^/]+-[A-Za-z0-9_-]{8}\\.\\w+)$");

    private static final List<String> SERVER_PREFIXES = List.of("/api", "/management", "/oauth2", "/login", "/logout", "/error");

    static final String IMMUTABLE = CacheControl.maxAge(Duration.ofDays(365)).cachePublic().immutable().getHeaderValue();

    static final String REVALIDATE = CacheControl.noCache().getHeaderValue();

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        String value = cacheControl(request);
        if (value != null) {
            response.setHeader(HttpHeaders.CACHE_CONTROL, value);
        }
        chain.doFilter(request, response);
    }

    /** Wert für {@code Cache-Control} oder {@code null}, wenn die Anfrage keine Datei der App ist. */
    static String cacheControl(HttpServletRequest request) {
        if (!"GET".equals(request.getMethod()) && !"HEAD".equals(request.getMethod())) {
            return null;
        }
        String path = request.getRequestURI().substring(request.getContextPath().length());
        if (SERVER_PREFIXES.stream().anyMatch(prefix -> path.equals(prefix) || path.startsWith(prefix + "/"))) {
            return null;
        }
        if (HASHED.matcher(path).matches()) {
            return IMMUTABLE;
        }
        return path.contains(".") ? REVALIDATE : null;
    }
}
