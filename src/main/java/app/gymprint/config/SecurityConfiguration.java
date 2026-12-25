package app.gymprint.config;

import app.gymprint.account.service.ProfileSyncOidcUserService;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.security.ContentSecurityPolicyHeaderWriter;
import app.gymprint.security.KeycloakActions;
import app.gymprint.security.KeycloakAuthoritiesMapper;
import app.gymprint.security.LoginMetrics;
import app.gymprint.security.SessionBackChannelLogoutHandler;
import app.gymprint.security.TokenRefreshFilter;
import app.gymprint.web.filter.SpaWebFilter;
import app.gymprint.web.filter.StaticCacheFilter;
import app.gymprint.web.rest.errors.ProblemResponseWriter;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.endpoint.RestClientAuthorizationCodeTokenResponseClient;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

/**
 * Anmeldung als Backend-for-Frontend: Der Server führt den OAuth-2.0-Code-Flow mit Keycloak aus und hält
 * die Tokens in der Sitzung; der Browser bekommt nur ein Sitzungscookie und ein CSRF-Cookie (docs/02 §3.5).
 * Native Apps mit Zugriffstoken nehmen {@link AppApiSecurityConfiguration} (ADR 0127).
 * Sicherheitsheader siehe ADR 0006; Sitzungsdauer und Token-Erneuerung folgen in #42.
 */
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class SecurityConfiguration {

    static final String PERMISSIONS_POLICY =
        "camera=(self), microphone=(self), geolocation=(self), payment=(), usb=(), serial=(), bluetooth=(), " +
        "midi=(), magnetometer=(), gyroscope=(), accelerometer=(), display-capture=(), interest-cohort=()";

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        ClientRegistrationRepository clientRegistrations,
        ProblemResponseWriter problems,
        OAuth2AuthorizedClientManager authorizedClients,
        FindByIndexNameSessionRepository<? extends Session> sessions,
        UserProfileService profiles,
        RestClientAuthorizationCodeTokenResponseClient authorizationCodeTokens,
        ObjectProvider<MeterRegistry> meters
    ) throws Exception {
        // Anmeldungen zählen (Login-Fehlerrate, #124); Verhalten wie die Vorgaben von Spring Security
        var logins = new LoginMetrics(meters);
        // Abmelden per Formular-POST mit CSRF: Gymprint-Sitzung endet, dann RP-initiierter Logout bei Keycloak (#42)
        var logoutSuccess = new OidcClientInitiatedLogoutSuccessHandler(clientRegistrations);
        logoutSuccess.setPostLogoutRedirectUri("{baseUrl}/welcome");

        http
            // Das Share Target (#63) schickt das System ohne CSRF-Token; ohne Service Worker leitet SpaWebFilter nur weiter.
            // Webhooks von Stripe (#255) tragen statt eines CSRF-Tokens eine Signatur, die StripeWebhookService prüft.
            .csrf(csrf ->
                csrf
                    .spa()
                    .ignoringRequestMatchers(
                        PathPatternRequestMatcher.pathPattern(HttpMethod.POST, "/share-target"),
                        PathPatternRequestMatcher.pathPattern(HttpMethod.POST, "/api/public/billing/stripe/webhook")
                    )
            )
            .authorizeHttpRequests(auth ->
                auth
                    // Proben für Betrieb und Container: nur der Status, Details nur für Admins (show-details)
                    .requestMatchers("/management/health", "/management/health/liveness", "/management/health/readiness")
                    .permitAll()
                    // Betriebsansichten und Administration (#44)
                    .requestMatchers("/management/**", "/api/admin/**")
                    .hasAuthority(AuthoritiesConstants.ADMIN)
                    // Aktuelle Datenschutzhinweise, auch vor der Anmeldung (#45)
                    .requestMatchers("/api/public/**")
                    .permitAll()
                    .requestMatchers("/api/**")
                    .authenticated()
                    .anyRequest()
                    .permitAll()
            )
            .oauth2Login(login ->
                login
                    // Passkey einrichten (ADR 0120): kc_action an Keycloak, danach zurück zu den Einstellungen
                    .authorizationEndpoint(authorization -> authorization.authorizationRequestResolver(KeycloakActions.requestResolver(clientRegistrations)))
                    .successHandler(KeycloakActions.successHandler(logins.successHandler()))
                    .failureHandler(logins.failureHandler())
                    // Token-Abfrage über den ausgehenden Proxy (#123, OidcClientConfiguration)
                    .tokenEndpoint(token -> token.accessTokenResponseClient(authorizationCodeTokens))
                    .userInfoEndpoint(userInfo ->
                        userInfo
                            .userAuthoritiesMapper(new KeycloakAuthoritiesMapper())
                            // Gymprint-Profil bei jeder Anmeldung anlegen bzw. aus dem ID-Token abgleichen (#43)
                            .oidcUserService(new ProfileSyncOidcUserService(profiles))
                    )
            )
            .oauth2Client(Customizer.withDefaults())
            // Neue Sitzung (neue Zeile in http_session) statt nur neuer ID: Spring Session JDBC schreibt beim Speichern
            // die ID mit. Eine Anfrage mit dem Cookie der anonymen Sitzung, die vor dem Rückruf begann und danach endet
            // (z. B. der Service Worker beim ersten Besuch), setzte sonst die angemeldete Sitzung auf die alte ID zurück.
            .sessionManagement(session -> session.sessionFixation(fixation -> fixation.migrateSession()))
            .logout(logout -> logout.logoutSuccessHandler(logoutSuccess))
            // Keycloak meldet beendete SSO-Sitzungen an /logout/connect/back-channel/keycloak
            .oidcLogout(logout -> logout.backChannel(backChannel -> backChannel.logoutHandler(new SessionBackChannelLogoutHandler(sessions))))
            // REST-Aufrufe ohne Anmeldung bekommen 401 statt einer Weiterleitung zur Anmeldeseite.
            .exceptionHandling(exceptions ->
                exceptions
                    .defaultAuthenticationEntryPointFor(problems::unauthorized, PathPatternRequestMatcher.pathPattern("/api/**"))
                    .defaultAuthenticationEntryPointFor(problems::unauthorized, PathPatternRequestMatcher.pathPattern("/management/**"))
                    .defaultAccessDeniedHandlerFor(problems::forbidden, PathPatternRequestMatcher.pathPattern("/api/**"))
                    .defaultAccessDeniedHandlerFor(problems::forbidden, PathPatternRequestMatcher.pathPattern("/management/**"))
            )
            .headers(headers ->
                headers
                    // CSP mit Nonce je Anfrage, keine Inline-Skripte (ContentSecurityPolicyHeaderWriter, ADR 0006)
                    .addHeaderWriter(new ContentSecurityPolicyHeaderWriter())
                    .referrerPolicy(referrer -> referrer.policy(ReferrerPolicyHeaderWriter.ReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
                    .frameOptions(frame -> frame.deny())
                    .contentTypeOptions(Customizer.withDefaults())
                    // Nur über HTTPS (im Betrieb hinter dem Reverse Proxy, forward-headers-strategy); lokal über HTTP nie
                    .httpStrictTransportSecurity(hsts -> hsts.includeSubDomains(true).maxAgeInSeconds(Duration.ofDays(365).toSeconds()))
                    // Kamera (Scannen), Mikrofon (Sprache) und Standort (Gyms) nur für die eigene Seite
                    .addHeaderWriter(new StaticHeadersWriter("Permissions-Policy", PERMISSIONS_POLICY))
            )
            // Cache-Header der App-Dateien vor der Vorgabe von Spring Security (no-store), ADR 0013
            .addFilterBefore(new StaticCacheFilter(), BasicAuthenticationFilter.class)
            .addFilterAfter(new SpaWebFilter(), BasicAuthenticationFilter.class)
            // Sitzung an die Keycloak-Sitzung gekoppelt: Access-Token erneuern, bei abgelehntem Refresh abmelden
            .addFilterAfter(new TokenRefreshFilter(authorizedClients, problems::unauthorized), AuthorizationFilter.class);
        return http.build();
    }
}
