package app.gymprint.account.service;

import org.springframework.security.oauth2.client.oidc.userinfo.OidcUserRequest;
import org.springframework.security.oauth2.client.oidc.userinfo.OidcUserService;
import org.springframework.security.oauth2.client.userinfo.OAuth2UserService;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

/**
 * Lädt die Person bei der Anmeldung wie üblich aus dem ID-Token und gleicht danach das Gymprint-Profil ab
 * (docs/02 §3.5). Läuft genau einmal je Anmeldung, also auch nach Änderungen in Keycloak.
 */
public class ProfileSyncOidcUserService implements OAuth2UserService<OidcUserRequest, OidcUser> {

    private final OAuth2UserService<OidcUserRequest, OidcUser> delegate;
    private final UserProfileService profiles;

    public ProfileSyncOidcUserService(UserProfileService profiles) {
        this(new OidcUserService(), profiles);
    }

    ProfileSyncOidcUserService(OAuth2UserService<OidcUserRequest, OidcUser> delegate, UserProfileService profiles) {
        this.delegate = delegate;
        this.profiles = profiles;
    }

    @Override
    public OidcUser loadUser(OidcUserRequest request) throws OAuth2AuthenticationException {
        OidcUser user = delegate.loadUser(request);
        try {
            profiles.syncFromIdToken(user);
        } catch (AccountDeletionPendingException deleted) {
            // Keycloak kennt die Person noch, Gymprint nicht mehr (#52): keine Anmeldung, kein neues Profil
            throw new OAuth2AuthenticationException(new OAuth2Error("account_deleted"), deleted);
        }
        return user;
    }
}
