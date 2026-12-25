package app.gymprint.config;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.net.OutboundHttp;
import app.gymprint.security.AppTokenAuthenticator;
import app.gymprint.web.rest.errors.ProblemResponseWriter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtAudienceValidator;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.web.client.RestClient;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Fach-API für die nativen Apps (#3442, ADR 0127): Anfragen an {@code /api/**} mit {@code Authorization: Bearer} prüft
 * eine eigene Kette an Signatur, Ablauf, Aussteller und Zielgruppe des Zugriffstokens aus Keycloak, ohne Sitzung und ohne
 * CSRF. Alles andere, auch die PWA mit Cookie, läuft unverändert über {@link SecurityConfiguration}. Die Administration
 * nimmt keine Tokens der Apps an, auch nicht von Administratoren; {@code /management/**} liegt außerhalb dieser Kette.
 */
@Configuration(proxyBeanMethods = false)
public class AppApiSecurityConfiguration {

    private static final Logger LOG = LoggerFactory.getLogger(AppApiSecurityConfiguration.class);
    private static final Duration CONNECT_TIMEOUT = Duration.ofSeconds(5);
    private static final Duration READ_TIMEOUT = Duration.ofSeconds(10);

    @Bean
    @Order(2)
    SecurityFilterChain appApiFilterChain(
        HttpSecurity http,
        GymprintProperties properties,
        Clock clock,
        UserProfileService profiles,
        ProblemResponseWriter problems
    ) throws Exception {
        String issuer = properties.oidc().issuerUri().replaceAll("/+$", "");
        String endpoints = issuer + "/protocol/openid-connect";
        JwtDecoder decoder = decoder(issuer, endpoints + "/certs", properties.oidc().appAudience(), clock);
        var authenticator = new AppTokenAuthenticator(
            profiles::exists,
            profiles::syncFromIdToken,
            RestClient.builder().requestFactory(OutboundHttp.externalRequests(CONNECT_TIMEOUT, READ_TIMEOUT)).build(),
            endpoints + "/userinfo"
        );
        var challenge = new BearerTokenAuthenticationEntryPoint();
        var api = PathPatternRequestMatcher.pathPattern("/api/**");

        http
            .securityMatcher(request -> MetricsScrapeConfiguration.bearer(request) != null && api.matches(request))
            .authorizeHttpRequests(auth ->
                auth
                    .requestMatchers("/api/admin/**")
                    .denyAll()
                    .requestMatchers("/api/public/**")
                    .permitAll()
                    .anyRequest()
                    .authenticated()
            )
            .oauth2ResourceServer(server ->
                server
                    .jwt(jwt -> jwt.decoder(decoder).jwtAuthenticationConverter(authenticator))
                    .authenticationEntryPoint((request, response, exception) -> {
                        // WWW-Authenticate nach RFC 6750, Inhalt als Problem Details wie überall
                        challenge.commence(request, response, exception);
                        problems.unauthorized(request, response, exception);
                    })
                    .accessDeniedHandler(problems::forbidden)
            )
            .addFilterBefore(new KeycloakOutageFilter(problems), BearerTokenAuthenticationFilter.class)
            // Ohne none() bekäme ein mitgeschicktes Sitzungscookie eine neue ID, und der Browser wäre abgemeldet
            .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS).sessionFixation(fixation -> fixation.none()))
            .csrf(csrf -> csrf.disable())
            .requestCache(cache -> cache.disable())
            .logout(logout -> logout.disable());
        return http.build();
    }

    static JwtDecoder decoder(String issuer, String jwkSetUri, String audience, Clock clock) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder.withJwkSetUri(jwkSetUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .restOperations(OutboundHttp.externalOperations(CONNECT_TIMEOUT, READ_TIMEOUT))
            .build();
        // Keycloak und Gymprint haben eigene Uhren; mehr als eine halbe Minute Abweichung ist ein Fehler im Betrieb
        var timestamps = new JwtTimestampValidator(Duration.ofSeconds(30));
        timestamps.setClock(clock);
        timestamps.setAllowEmptyExpiryClaim(false);
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(timestamps, new JwtIssuerValidator(issuer), new JwtAudienceValidator(audience)));
        return decoder;
    }

    /**
     * Sind die Schlüssel oder das Konto in Keycloak nicht abrufbar, ist das Token nicht ungültig: 503 statt 401, damit die
     * App angemeldet bleibt und es später noch einmal versucht.
     */
    static final class KeycloakOutageFilter extends OncePerRequestFilter {

        private final ProblemResponseWriter problems;

        KeycloakOutageFilter(ProblemResponseWriter problems) {
            this.problems = problems;
        }

        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
            try {
                chain.doFilter(request, response);
            } catch (AuthenticationServiceException unavailable) {
                LOG.warn("Zugriffstoken nicht prüfbar, Keycloak nicht erreichbar ({})", cause(unavailable));
                problems.keycloakUnavailable(response);
            }
        }

        private static String cause(AuthenticationException exception) {
            return exception.getCause() == null ? exception.getClass().getSimpleName() : exception.getCause().getClass().getSimpleName();
        }
    }
}
