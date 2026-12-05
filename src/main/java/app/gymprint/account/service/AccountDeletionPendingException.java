package app.gymprint.account.service;

import org.springframework.security.core.AuthenticationException;

/**
 * Das Konto wird gerade gelöscht (#52): Fachdaten sind weg, Keycloak hat den Benutzer noch nicht gelöscht. Eine noch
 * gültige SSO-Sitzung darf kein neues Profil anlegen; die Anfrage gilt als nicht angemeldet (401).
 */
public class AccountDeletionPendingException extends AuthenticationException {

    public AccountDeletionPendingException() {
        super("Konto wird gelöscht");
    }
}
