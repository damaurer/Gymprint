package app.gymprint.security;

import java.time.Duration;
import java.util.function.Consumer;
import java.util.function.Predicate;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.util.StringUtils;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/**
 * Macht aus einem geprüften Zugriffstoken einer App die Anmeldung (#3442, ADR 0127) und gleicht das Profil ab wie die
 * Anmeldung im Browser ({@code ProfileSyncOidcUserService}): einmal je Token, also bei der Anmeldung und nach jeder
 * Erneuerung.
 *
 * <p>Ein Zugriffstoken gilt noch einige Minuten, nachdem das Konto gelöscht wurde. Fehlt das Profil, fragt der Server
 * deshalb zuerst Keycloak (UserInfo), ob es Konto und Sitzung noch gibt; sonst legte ein altes Token das gelöschte Profil
 * wieder an.
 */
public final class AppTokenAuthenticator implements Converter<Jwt, AppTokenAuthentication> {

    /** Länger als die Laufzeit eines Zugriffstokens (Realm: 5 Minuten). */
    private static final Duration RETENTION = Duration.ofMinutes(15);

    private final Predicate<String> profileExists;
    private final Consumer<OidcUser> syncProfile;
    private final RestClient keycloak;
    private final String userInfoUri;
    private final SingleFlight<Boolean> syncs = new SingleFlight<>(RETENTION, 100_000);

    public AppTokenAuthenticator(Predicate<String> profileExists, Consumer<OidcUser> syncProfile, RestClient keycloak, String userInfoUri) {
        this.profileExists = profileExists;
        this.syncProfile = syncProfile;
        this.keycloak = keycloak;
        this.userInfoUri = userInfoUri;
    }

    @Override
    public AppTokenAuthentication convert(Jwt token) {
        if (!StringUtils.hasText(token.getSubject()) || !StringUtils.hasText(token.getId())) {
            throw new InvalidBearerTokenException("Token ohne Person oder Kennung");
        }
        var authentication = new AppTokenAuthentication(token, KeycloakAuthoritiesMapper.authoritiesFrom(token.getClaims()));
        if (!profileExists.test(token.getSubject())) {
            requireLiveAccount(token);
        }
        syncs.run(token.getId(), () -> {
            syncProfile.accept(authentication.getPrincipal());
            return Boolean.TRUE;
        });
        return authentication;
    }

    private void requireLiveAccount(Jwt token) {
        try {
            keycloak.get().uri(userInfoUri).headers(headers -> headers.setBearerAuth(token.getTokenValue())).retrieve().toBodilessEntity();
        } catch (HttpClientErrorException.Unauthorized | HttpClientErrorException.Forbidden ended) {
            throw new InvalidBearerTokenException("Konto oder Sitzung beendet");
        } catch (RestClientException unreachable) {
            throw new AuthenticationServiceException("Keycloak nicht erreichbar", unreachable);
        }
    }
}
