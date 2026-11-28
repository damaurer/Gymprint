package app.gymprint.account.service;

import java.util.UUID;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.stereotype.Service;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;

/**
 * Die angemeldete Person als Eigentümer (docs/02 §3.2). Der einzige Weg zur {@code ownerId}: Sie kommt immer aus dem
 * Sicherheitskontext, nie aus Pfad, Abfrageparametern oder Request-Inhalt.
 */
@Service
public class CurrentUserService {

    private static final String CACHE = CurrentUserService.class.getName() + ".OWNER_ID";

    private final UserProfileService profiles;
    private final AccountActivityService activity;

    public CurrentUserService(UserProfileService profiles, AccountActivityService activity) {
        this.profiles = profiles;
        this.activity = activity;
    }

    /** Profil-ID der angemeldeten Person; ohne Anmeldung {@link AuthenticationCredentialsNotFoundException} (401). */
    public UUID ownerId() {
        OidcUser user = currentUser();
        RequestAttributes request = RequestContextHolder.getRequestAttributes();
        // Einmal je Anfrage nachschlagen; das Subject ist Teil des Schlüssels, falls sich die Anmeldung ändert
        String key = CACHE + ":" + user.getSubject();
        if (request != null && request.getAttribute(key, RequestAttributes.SCOPE_REQUEST) instanceof UUID cached) {
            return cached;
        }
        UUID ownerId = profiles.profileIdFor(user);
        if (request != null) {
            request.setAttribute(key, ownerId, RequestAttributes.SCOPE_REQUEST);
            // Aktive Konten (#103): nur für Anfragen, höchstens einmal je Person und Tag
            activity.touch(ownerId);
        }
        return ownerId;
    }

    private static OidcUser currentUser() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication != null && authentication.isAuthenticated() && authentication.getPrincipal() instanceof OidcUser user) {
            return user;
        }
        throw new AuthenticationCredentialsNotFoundException("Keine Anmeldung");
    }
}
