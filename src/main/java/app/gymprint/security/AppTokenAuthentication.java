package app.gymprint.security;

import java.util.Collection;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * Anmeldung einer nativen App mit einem Zugriffstoken (#3442, ADR 0127). Der Principal ist wie bei der Sitzung ein
 * {@link OidcUser} mit den Claims des Tokens, damit {@code CurrentUserService} und die Endpunkte nicht unterscheiden
 * müssen, woher die Anmeldung kommt. {@code getName()} ist wie dort das Subject.
 */
public final class AppTokenAuthentication extends AbstractAuthenticationToken {

    private static final long serialVersionUID = 1L;

    private final OidcUser user;

    public AppTokenAuthentication(Jwt token, Collection<? extends GrantedAuthority> authorities) {
        super(authorities);
        this.user = new DefaultOidcUser(authorities, new OidcIdToken(token.getTokenValue(), token.getIssuedAt(), token.getExpiresAt(), token.getClaims()));
        setAuthenticated(true);
    }

    @Override
    public OidcUser getPrincipal() {
        return user;
    }

    /** Das Token bleibt im Principal; als Zugangsdaten wird es nicht weitergereicht. */
    @Override
    public Object getCredentials() {
        return "";
    }
}
