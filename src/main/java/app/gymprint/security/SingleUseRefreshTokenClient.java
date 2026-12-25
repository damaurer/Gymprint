package app.gymprint.security;

import java.time.Duration;
import org.springframework.security.oauth2.client.endpoint.OAuth2AccessTokenResponseClient;
import org.springframework.security.oauth2.client.endpoint.OAuth2RefreshTokenGrantRequest;
import org.springframework.security.oauth2.core.endpoint.OAuth2AccessTokenResponse;

/**
 * Löst jedes Refresh-Token der Sitzungen nur einmal ein (#3442, ADR 0127). Keycloak entwertet Refresh-Tokens nach
 * Gebrauch; die PWA schickt aber oft mehrere Anfragen gleichzeitig, und jede hat beim Laden der Sitzung dasselbe alte
 * Token gesehen. Ohne diese Stelle lehnte Keycloak die zweite ab, und {@link TokenRefreshFilter} meldete die Person ab.
 * Hier bekommen alle dieselbe Antwort, auch Anfragen, die kurz danach noch mit der alten Sitzung ankommen.
 */
public final class SingleUseRefreshTokenClient implements OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest> {

    /** Länger als eine übliche Anfrage und nicht länger als ein Access-Token gilt. */
    static final Duration RETENTION = Duration.ofMinutes(4);

    private final OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest> delegate;
    private final SingleFlight<OAuth2AccessTokenResponse> refreshes = new SingleFlight<>(RETENTION, 100_000);

    public SingleUseRefreshTokenClient(OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest> delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AccessTokenResponse getTokenResponse(OAuth2RefreshTokenGrantRequest request) {
        return refreshes.run(request.getRefreshToken().getTokenValue(), () -> delegate.getTokenResponse(request));
    }
}
