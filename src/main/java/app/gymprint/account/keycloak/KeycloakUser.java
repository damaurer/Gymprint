package app.gymprint.account.keycloak;

import java.util.List;

/**
 * Ein Benutzer im Realm, so weit Einladungen ihn brauchen.
 *
 * @param id Benutzer-ID in Keycloak (gleich dem Subject im ID-Token)
 * @param emailVerified E-Mail über den Einladungslink bestätigt
 * @param requiredActions noch offene Aktionen, z. B. {@code UPDATE_PASSWORD}
 */
public record KeycloakUser(String id, boolean emailVerified, List<String> requiredActions) {
    public KeycloakUser {
        requiredActions = requiredActions == null ? List.of() : List.copyOf(requiredActions);
    }

    /** Passwort gesetzt und E-Mail bestätigt: Die Einladung ist eingelöst, auch ohne Anmeldung in Gymprint. */
    public boolean completedInvitation() {
        return emailVerified && !requiredActions.contains(KeycloakAdminClient.UPDATE_PASSWORD);
    }
}
