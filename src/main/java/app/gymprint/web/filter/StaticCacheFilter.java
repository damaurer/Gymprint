package app.gymprint.web.filter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.filter.ShallowEtagHeaderFilter;

/**
 * Cache-Header für die Dateien der App (#38, ADR 0013). Dateien mit Hash im Namen ändern nie ihren Inhalt und gelten
 * ein Jahr; alles andere (Service Worker, Manifest, Schriften, Übersetzungen, Symbole) prüft der Browser bei jedem
 * Abruf nach. {@code index.html} setzt {@link SpaWebFilter} ({@code no-store}, wegen der Nonce). Antworten des Servers
 * (API, Anmeldung, Betrieb) behalten die Vorgabe von Spring Security.
 *
 * <p>Außerdem stellt der Filter bei Dateien der App Brotli in {@code Accept-Encoding} nach vorn (#278, ADR 0114): Spring
 * ({@code EncodedResourceResolver}) nimmt die erste vorab komprimierte Fassung in der Reihenfolge des Browsers, und
 * Browser nennen {@code gzip} vor {@code br}.
 *
 * <p>Dateien ohne Hash bekommen ein ETag aus ihrem Inhalt, und der Server wertet {@code Last-Modified} nicht aus
 * ({@code spring.web.resources.cache.use-last-modified: false}). Jib setzt im Image jede Datei auf denselben Zeitpunkt
 * (1970-01-01T00:00:01Z); mit {@code Last-Modified} beantwortete der Server deshalb jede Nachfrage des Browsers mit 304,
 * und Übersetzungen, Service Worker und Symbole blieben nach einem Update auf altem Stand (rohe Schlüssel in der
 * Oberfläche).
 */
public class StaticCacheFilter extends OncePerRequestFilter {

    /**
     * Angular-Build mit {@code outputHashing: all}: {@code main-XI23RQDE.js}, {@code chunk-B2IMc-d-.js}, {@code media/…};
     * Animationen der Übungen mit Prüfsumme im Namen: {@code exercise-media/ex-squat-1a2b3c4d.mp4} (ADR 0118).
     */
    private static final Pattern HASHED = Pattern.compile("^/(?:[\\w.-]+-[A-Za-z0-9_-]{8}\\.(?:js|css)|media/[^/]+-[A-Za-z0-9_-]{8}\\.\\w+|exercise-media/[\\w-]+-[0-9a-f]{8}\\.(?:webm|mp4|webp))$");

    private static final List<String> SERVER_PREFIXES = List.of("/api", "/management", "/oauth2", "/login", "/logout", "/error");

    static final String IMMUTABLE = CacheControl.maxAge(Duration.ofDays(365)).cachePublic().immutable().getHeaderValue();

    static final String REVALIDATE = CacheControl.noCache().getHeaderValue();

    /** ETag aus dem Inhalt (je Kodierung), 304 bei {@code If-None-Match}; nur für Dateien ohne Hash. */
    private final ShallowEtagHeaderFilter etags = new ShallowEtagHeaderFilter();

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        String value = cacheControl(request);
        if (value != null) {
            response.setHeader(HttpHeaders.CACHE_CONTROL, value);
        }
        String acceptEncoding = request.getHeader(HttpHeaders.ACCEPT_ENCODING);
        String preferred = value == null ? acceptEncoding : brotliFirst(acceptEncoding);
        HttpServletRequest effective = preferred == null || preferred.equals(acceptEncoding) ? request : withAcceptEncoding(request, preferred);
        if (REVALIDATE.equals(value)) {
            etags.doFilter(effective, response, chain);
        } else {
            chain.doFilter(effective, response);
        }
    }

    /** {@code br} als erste Angabe, sonst unverändert; abgelehntes {@code br;q=0} bleibt stehen. */
    static String brotliFirst(String acceptEncoding) {
        if (acceptEncoding == null) {
            return null;
        }
        List<String> codings = new ArrayList<>(Arrays.stream(acceptEncoding.split(",")).map(String::trim).filter(c -> !c.isEmpty()).toList());
        int brotli = -1;
        for (int i = 0; i < codings.size(); i++) {
            String coding = codings.get(i);
            int parameters = coding.indexOf(';');
            if ((parameters < 0 ? coding : coding.substring(0, parameters)).trim().equalsIgnoreCase("br")) {
                brotli = i;
                break;
            }
        }
        if (brotli <= 0 || codings.get(brotli).replace(" ", "").matches("(?i)br;q=0(\\.0*)?")) {
            return acceptEncoding;
        }
        codings.addFirst(codings.remove(brotli));
        return String.join(", ", codings);
    }

    private static HttpServletRequest withAcceptEncoding(HttpServletRequest request, String acceptEncoding) {
        return new HttpServletRequestWrapper(request) {
            @Override
            public String getHeader(String name) {
                return HttpHeaders.ACCEPT_ENCODING.equalsIgnoreCase(name) ? acceptEncoding : super.getHeader(name);
            }

            @Override
            public Enumeration<String> getHeaders(String name) {
                return HttpHeaders.ACCEPT_ENCODING.equalsIgnoreCase(name)
                    ? Collections.enumeration(List.of(acceptEncoding))
                    : super.getHeaders(name);
            }
        };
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
