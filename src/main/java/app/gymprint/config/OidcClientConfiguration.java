package app.gymprint.config;

import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.oidc.IdTokenClaimNames;

/**
 * Client-Registrierung für Keycloak mit festen Endpunkten statt Discovery beim Start.
 * So startet die Anwendung auch, wenn Keycloak gerade nicht erreichbar ist; nur die Anmeldung wartet darauf.
 */
@Configuration(proxyBeanMethods = false)
public class OidcClientConfiguration {

    public static final String REGISTRATION_ID = "keycloak";

    @Bean
    ClientRegistrationRepository clientRegistrationRepository(GymprintProperties properties) {
        return new InMemoryClientRegistrationRepository(keycloak(properties.oidc()));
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
