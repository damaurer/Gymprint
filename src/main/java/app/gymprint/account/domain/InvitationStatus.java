package app.gymprint.account.domain;

/** Status einer Einladung (FA-AUTH-09). */
public enum InvitationStatus {
    /** Link verschickt, noch nicht eingelöst. */
    OPEN,
    /** Passwort gesetzt oder erste Anmeldung erfolgt. */
    ACCEPTED,
    /** Frist verstrichen; der unbestätigte Keycloak-Benutzer ist gelöscht. */
    EXPIRED,
    /** Durch Administration oder einladendes Mitglied zurückgenommen; der Keycloak-Benutzer ist gelöscht. */
    REVOKED,
}
