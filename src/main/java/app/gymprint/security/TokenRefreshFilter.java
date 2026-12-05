package app.gymprint.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.ClientAuthorizationRequiredException;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.OAuth2AuthorizationException;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Koppelt die Gymprint-Sitzung an die Keycloak-Sitzung (docs/02 §3.1, #42): Vor jedem API-Aufruf holt der
 * {@link OAuth2AuthorizedClientManager} ein neues Access-Token, sobald das alte abläuft. Lehnt Keycloak den
 * Refresh-Token ab ({@code invalid_grant}, z. B. weil die SSO-Sitzung beendet oder abgelaufen ist), endet auch
 * die Gymprint-Sitzung und die App bekommt 401. Ist Keycloak nur nicht erreichbar, bleibt die Sitzung bestehen.
 */
public class TokenRefreshFilter extends OncePerRequestFilter {

    private static final Logger LOG = LoggerFactory.getLogger(TokenRefreshFilter.class);

    private final OAuth2AuthorizedClientManager clients;
    private final AuthenticationEntryPoint unauthorized;

    public TokenRefreshFilter(OAuth2AuthorizedClientManager clients, AuthenticationEntryPoint unauthorized) {
        this.clients = clients;
        this.unauthorized = unauthorized;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !request.getRequestURI().startsWith(request.getContextPath() + "/api/");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication instanceof OAuth2AuthenticationToken token) {
            try {
                OAuth2AuthorizeRequest authorize = OAuth2AuthorizeRequest.withClientRegistrationId(token.getAuthorizedClientRegistrationId())
                    .principal(token)
                    .attribute(HttpServletRequest.class.getName(), request)
                    .attribute(HttpServletResponse.class.getName(), response)
                    .build();
                if (clients.authorize(authorize) == null) {
                    signOut(request, response);
                    return;
                }
            } catch (ClientAuthorizationRequiredException e) {
                // Kein Token mehr in der Sitzung (z. B. nach abgelehntem Refresh)
                signOut(request, response);
                return;
            } catch (OAuth2AuthorizationException e) {
                if (OAuth2ErrorCodes.INVALID_GRANT.equals(e.getError().getErrorCode())) {
                    signOut(request, response);
                    return;
                }
                // Keycloak nicht erreichbar oder gestört: die eigene Sitzung trägt weiter, beim nächsten Aufruf neuer Versuch
                LOG.warn("Token-Erneuerung fehlgeschlagen: {}", e.getError().getErrorCode());
            }
        }
        chain.doFilter(request, response);
    }

    private void signOut(HttpServletRequest request, HttpServletResponse response) throws IOException, ServletException {
        SecurityContextHolder.clearContext();
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        unauthorized.commence(request, response, new InsufficientAuthenticationException("SSO-Sitzung beendet"));
    }
}
