package app.gymprint.config;

import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.security.KeycloakAuthoritiesMapper;
import app.gymprint.web.filter.SpaWebFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;

/**
 * Anmeldung als Backend-for-Frontend: Der Server führt den OAuth-2.0-Code-Flow mit Keycloak aus und hält
 * die Tokens in der Sitzung; der Browser bekommt nur ein Sitzungscookie und ein CSRF-Cookie (docs/02 §3.5).
 * Ausbau (Sitzungsdauer, Token-Erneuerung, Header) folgt in #31 und #42.
 */
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http, ClientRegistrationRepository clientRegistrations) throws Exception {
        var logoutSuccess = new OidcClientInitiatedLogoutSuccessHandler(clientRegistrations);
        logoutSuccess.setPostLogoutRedirectUri("{baseUrl}/");

        http
            .csrf(csrf -> csrf.spa())
            .authorizeHttpRequests(auth ->
                auth
                    .requestMatchers("/management/health", "/management/health/**", "/management/info")
                    .permitAll()
                    .requestMatchers("/management/**")
                    .hasAuthority(AuthoritiesConstants.ADMIN)
                    .requestMatchers("/api/**")
                    .authenticated()
                    .anyRequest()
                    .permitAll()
            )
            .oauth2Login(login -> login.userInfoEndpoint(userInfo -> userInfo.userAuthoritiesMapper(new KeycloakAuthoritiesMapper())))
            .oauth2Client(Customizer.withDefaults())
            .logout(logout -> logout.logoutSuccessHandler(logoutSuccess))
            // REST-Aufrufe ohne Anmeldung bekommen 401 statt einer Weiterleitung zur Anmeldeseite.
            .exceptionHandling(exceptions ->
                exceptions.defaultAuthenticationEntryPointFor(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                    PathPatternRequestMatcher.pathPattern("/api/**")
                )
            )
            .headers(headers ->
                headers
                    .contentSecurityPolicy(csp ->
                        csp.policyDirectives(
                            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " +
                            "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
                        )
                    )
                    .referrerPolicy(referrer -> referrer.policy(ReferrerPolicyHeaderWriter.ReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
            )
            .addFilterAfter(new SpaWebFilter(), BasicAuthenticationFilter.class);
        return http.build();
    }
}
