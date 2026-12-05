package app.gymprint.account.service;

import app.gymprint.account.domain.UserProfile;
import java.util.UUID;

/** Profil für den Client; das Keycloak-Subject bleibt auf dem Server. */
public record UserProfileDto(UUID id, String displayName, String email, String language, String timeZone) {
    public static UserProfileDto of(UserProfile profile) {
        return new UserProfileDto(profile.getId(), profile.getDisplayName(), profile.getEmail(), profile.getLanguage(), profile.getTimeZone());
    }
}
