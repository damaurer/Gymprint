package app.gymprint.config;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.util.StringUtils;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Abruf der Metriken durch Prometheus (#124, docs/03 B6, ADR 0097): {@code GET /management/prometheus} mit
 * {@code Authorization: Bearer <GYMPRINT_METRICS_TOKEN>}, ohne Sitzung und ohne CSRF. Prometheus erreicht Gymprint nur
 * im internen Netz; von außen sperrt Caddy den Pfad. Ohne Token-Kopfzeile gilt die übliche Kette (Administratoren mit
 * Sitzung, #44). Ohne konfiguriertes Token wird jedes Bearer-Token abgelehnt.
 */
@Configuration(proxyBeanMethods = false)
public class MetricsScrapeConfiguration {

    static final String PATH = "/management/prometheus";
    static final String AUTHORITY = "ROLE_METRICS_SCRAPER";

    @Bean
    @Order(1)
    SecurityFilterChain metricsScrapeFilterChain(HttpSecurity http, @Value("${gymprint.metrics.scrape-token:}") String token) throws Exception {
        http
            .securityMatcher(request -> PATH.equals(request.getRequestURI()) && bearer(request) != null)
            .authorizeHttpRequests(auth -> auth.anyRequest().hasAuthority(AUTHORITY))
            .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .requestCache(cache -> cache.disable())
            .securityContext(context -> context.requireExplicitSave(true))
            .exceptionHandling(exceptions -> exceptions.authenticationEntryPoint((request, response, e) -> response.sendError(HttpServletResponse.SC_UNAUTHORIZED)))
            .addFilterBefore(new ScrapeTokenFilter(token), BasicAuthenticationFilter.class);
        return http.build();
    }

    static String bearer(HttpServletRequest request) {
        String header = request.getHeader(HttpHeaders.AUTHORIZATION);
        return header != null && header.regionMatches(true, 0, "Bearer ", 0, 7) ? header.substring(7).strip() : null;
    }

    /** Vergleicht das Token in konstanter Zeit; bei Erfolg nur die Berechtigung zum Abruf der Metriken. */
    static final class ScrapeTokenFilter extends OncePerRequestFilter {

        private final byte[] expected;

        ScrapeTokenFilter(String token) {
            this.expected = StringUtils.hasText(token) ? token.strip().getBytes(StandardCharsets.UTF_8) : null;
        }

        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
            String presented = bearer(request);
            if (expected != null && presented != null && MessageDigest.isEqual(expected, presented.getBytes(StandardCharsets.UTF_8))) {
                var context = SecurityContextHolder.createEmptyContext();
                context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated("prometheus", null, List.of(new SimpleGrantedAuthority(AUTHORITY))));
                SecurityContextHolder.setContext(context);
            }
            chain.doFilter(request, response);
        }
    }
}
