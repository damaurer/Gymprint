package app.gymprint.config;

import app.gymprint.net.OutboundHttp;
import app.gymprint.security.SingleUseRefreshTokenClient;
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.converter.FormHttpMessageConverter;
import org.springframework.security.oauth2.client.endpoint.OAuth2AccessTokenResponseClient;
import org.springframework.security.oauth2.client.endpoint.OAuth2RefreshTokenGrantRequest;
import org.springframework.security.oauth2.client.endpoint.RestClientAuthorizationCodeTokenResponseClient;
import org.springframework.security.oauth2.client.endpoint.RestClientRefreshTokenTokenResponseClient;
import org.springframework.security.oauth2.client.http.OAuth2ErrorResponseErrorHandler;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.http.converter.OAuth2AccessTokenResponseHttpMessageConverter;
import org.springframework.security.oauth2.core.oidc.IdTokenClaimNames;
import org.springframework.web.client.RestClient;

/**
 * Client-Registrierung für Keycloak mit festen Endpunkten statt Discovery beim Start.
 * So startet die Anwendung auch, wenn Keycloak gerade nicht erreichbar ist; nur die Anmeldung wartet darauf.
 *
 * <p>Token-Abfragen (Anmeldung und Erneuerung) nehmen den Client aus {@link OutboundHttp} (#123, ADR 0096) statt des
 * {@link RestClient}, den Spring Security sonst selbst baut; so gehen alle externen Ziele über dieselbe Stelle.
 * ID-Token-Schlüssel und Benutzerinfo holt Spring Security über {@code RestTemplate}, das den Proxy aus den
 * Systemeigenschaften ebenfalls nimmt.
 */
@Configuration(proxyBeanMethods = false)
public class OidcClientConfiguration {

    public static final String REGISTRATION_ID = "keycloak";

    @Bean
    ClientRegistrationRepository clientRegistrationRepository(GymprintProperties properties) {
        return new InMemoryClientRegistrationRepository(keycloak(properties.oidc()));
    }

    @Bean
    RestClientAuthorizationCodeTokenResponseClient authorizationCodeTokenClient() {
        var client = new RestClientAuthorizationCodeTokenResponseClient();
        client.setRestClient(tokenRestClient());
        return client;
    }

    /** Mit {@link SingleUseRefreshTokenClient}, weil Keycloak Refresh-Tokens nach Gebrauch entwertet (ADR 0127). */
    @Bean
    OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest> refreshTokenClient() {
        var client = new RestClientRefreshTokenTokenResponseClient();
        client.setRestClient(tokenRestClient());
        return new SingleUseRefreshTokenClient(client);
    }

    /** Wie die Vorgabe von Spring Security, nur mit dem Client aus {@link OutboundHttp}. */
    static RestClient tokenRestClient() {
        return RestClient.builder()
            .requestFactory(OutboundHttp.externalRequests(Duration.ofSeconds(10), Duration.ofSeconds(30)))
            .configureMessageConverters(converters ->
                converters.addCustomConverter(new FormHttpMessageConverter()).addCustomConverter(new OAuth2AccessTokenResponseHttpMessageConverter())
            )
            .defaultStatusHandler(new OAuth2ErrorResponseErrorHandler())
            .build();
    }

    static ClientRegistration keycloak(GymprintProperties.Oidc oidc) {
        String issuer = oidc.issuerUri().replaceAll("/+$", "");
        String endpoints = issuer + "/protocol/openid-connect";
        return ClientRegistration.withRegistrationId(REGISTRATION_ID)
            .clientId(oidc.clientId())
            .clientSecret(oidc.clientSecret())
            .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
            .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
            .scope("openid", "profile", "email")
            .issuerUri(issuer)
            .authorizationUri(endpoints + "/auth")
            .tokenUri(endpoints + "/token")
            .jwkSetUri(endpoints + "/certs")
            .userInfoUri(endpoints + "/userinfo")
            .userNameAttributeName(IdTokenClaimNames.SUB)
            .providerConfigurationMetadata(Map.of("end_session_endpoint", endpoints + "/logout"))
            .clientName("Keycloak")
            .build();
    }
}
