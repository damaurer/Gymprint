package app.gymprint.security;

import java.util.Collections;
import org.springframework.security.oauth2.client.oidc.authentication.logout.OidcLogoutToken;
import org.springframework.security.oauth2.client.oidc.session.OidcSessionInformation;
import org.springframework.security.oauth2.client.oidc.session.OidcSessionRegistry;

/**
 * Ersetzt das Sitzungsregister im Speicher, das Spring Security für den Back-Channel-Logout anlegt: Die Zuordnung
 * Person → Sitzung kennt Spring Session schon über den Principal-Index ({@link SessionBackChannelLogoutHandler}).
 * Ohne diesen Ersatz wüchse das Register mit jeder Anmeldung und ginge beim Neustart verloren.
 */
public class NoOpOidcSessionRegistry implements OidcSessionRegistry {

    @Override
    public void saveSessionInformation(OidcSessionInformation info) {
        // nichts zu tun
    }

    @Override
    public OidcSessionInformation removeSessionInformation(String clientSessionId) {
        return null;
    }

    @Override
    public Iterable<OidcSessionInformation> removeSessionInformation(OidcLogoutToken logoutToken) {
        return Collections.emptyList();
    }
}
