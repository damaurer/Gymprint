package app.gymprint.security;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.Objects;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.oauth2.client.oidc.authentication.logout.OidcLogoutToken;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.web.authentication.logout.LogoutHandler;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

/**
 * Back-Channel-Logout (OIDC, #42): Keycloak meldet das Ende einer SSO-Sitzung mit einem Logout-Token.
 * Statt der Vorgabe von Spring Security (Sitzungsregister im Speicher und Aufruf von /logout an sich selbst) löscht
 * dieser Handler die passenden Sitzungen direkt in Spring Session. So wirkt die Abmeldung auch nach einem Neustart
 * und auf jeder Instanz. Gesucht wird über den Index des Principal-Namens (= {@code sub}); gibt Keycloak eine
 * {@code sid} mit, endet nur die Sitzung mit derselben SSO-Sitzung, sonst alle Sitzungen der Person.
 */
public class SessionBackChannelLogoutHandler implements LogoutHandler {

    private static final Logger LOG = LoggerFactory.getLogger(SessionBackChannelLogoutHandler.class);

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionBackChannelLogoutHandler(FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    @Override
    public void logout(HttpServletRequest request, HttpServletResponse response, Authentication authentication) {
        if (!(authentication.getPrincipal() instanceof OidcLogoutToken token)) {
            return;
        }
        int ended = 0;
        for (var entry : sessions.findByPrincipalName(token.getSubject()).entrySet()) {
            if (token.getSessionId() == null || token.getSessionId().equals(ssoSessionId(entry.getValue()))) {
                sessions.deleteById(entry.getKey());
                ended++;
            }
        }
        LOG.info("Back-Channel-Logout: {} Sitzung(en) beendet", ended);
    }

    private static String ssoSessionId(Session session) {
        SecurityContext context = session.getAttribute(HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        if (context != null && context.getAuthentication() != null && context.getAuthentication().getPrincipal() instanceof OidcUser user) {
            return Objects.toString(user.getIdToken().getClaim("sid"), null);
        }
        return null;
    }
}
