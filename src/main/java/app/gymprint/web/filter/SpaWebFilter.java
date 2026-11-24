package app.gymprint.web.filter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Leitet alle Pfade der Angular-App (ohne Dateiendung, nicht API, nicht Anmeldung, nicht Betrieb) auf
 * {@code index.html} weiter, damit der Angular-Router echte Pfade wie {@code /plans/42} bedienen kann.
 */
public class SpaWebFilter extends OncePerRequestFilter {

    private static final List<String> SERVER_PREFIXES = List.of("/api", "/management", "/oauth2", "/login", "/logout", "/error");

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        if (isAppRoute(request)) {
            request.getRequestDispatcher("/index.html").forward(request, response);
            return;
        }
        chain.doFilter(request, response);
    }

    static boolean isAppRoute(HttpServletRequest request) {
        if (!"GET".equals(request.getMethod())) {
            return false;
        }
        String path = request.getRequestURI().substring(request.getContextPath().length());
        if (path.isEmpty() || "/".equals(path) || path.contains(".")) {
            return false;
        }
        return SERVER_PREFIXES.stream().noneMatch(prefix -> path.equals(prefix) || path.startsWith(prefix + "/"));
    }
}
