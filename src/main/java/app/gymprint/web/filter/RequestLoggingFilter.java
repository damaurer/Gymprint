package app.gymprint.web.filter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Eine Zeile je API-Anfrage: Methode, Pfad, maskierte Abfrageparameter, Status, Dauer. Nie Anfrage- oder
 * Antwortinhalte (TNFA-05). Werte von Abfrageparametern erscheinen nur für unkritische Namen; alle übrigen
 * (u. a. {@code token}, {@code lat}, {@code lon}, {@code code}, {@code state}) werden als {@code ***} geschrieben.
 */
public class RequestLoggingFilter extends OncePerRequestFilter {

    private static final Logger LOG = LoggerFactory.getLogger("app.gymprint.request");

    /** Parameter, deren Werte keine Inhalte sein können. */
    static final Set<String> VISIBLE_PARAMETERS = Set.of("page", "size", "sort", "since", "scopeSince", "lang");

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI();
        // Statische Dateien und Health-Abfragen der Orchestrierung würden das Log nur füllen
        return !(path.startsWith("/api/") || path.startsWith("/oauth2/") || path.startsWith("/login/") || path.startsWith("/logout"));
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long millis = (System.nanoTime() - start) / 1_000_000;
            LOG.info("{} {}{} -> {} in {} ms", request.getMethod(), request.getRequestURI(), maskQuery(request.getQueryString()), response.getStatus(), millis);
        }
    }

    static String maskQuery(String query) {
        if (query == null || query.isEmpty()) {
            return "";
        }
        return Arrays.stream(query.split("&"))
            .map(pair -> {
                int separator = pair.indexOf('=');
                String name = separator < 0 ? pair : pair.substring(0, separator);
                return VISIBLE_PARAMETERS.contains(name) ? pair : name + "=***";
            })
            .collect(Collectors.joining("&", "?", ""));
    }
}
