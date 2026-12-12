package app.gymprint.account.keycloak;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/**
 * Keycloak ist nicht erreichbar oder lehnt den Service-Account ab; Einladungen gehen nur online (docs/02 §3.6). Der
 * {@link Reason} sagt der Administration, wo sie suchen muss (Fehlerschlüssel je Grund, docs/betrieb/keycloak.md).
 */
public class KeycloakUnavailableException extends GymprintException {

    /** Warum die Admin-API von Keycloak nicht ging; je Grund ein eigener Fehlerschlüssel. */
    public enum Reason {
        /** Netzfehler, Zeitüberschreitung oder Serverfehler von Keycloak (auch der ausgehende Proxy). */
        UNREACHABLE("error.invitation.keycloakUnavailable"),
        /** Der Token-Endpunkt lehnt {@code gymprint-admin-client} ab: Geheimnis fehlt oder passt nicht. */
        CLIENT_REJECTED("error.invitation.keycloakClientRejected"),
        /** Token da, aber die Admin-API lehnt ab (Rollen, Scope {@code kc-admin-api}) oder ist von außen gesperrt. */
        ADMIN_API_DENIED("error.invitation.keycloakAdminDenied"),
        /** Keycloak lehnt die Aktions-E-Mail ab: Client oder Redirect-URI {@code /welcome} nicht eingetragen. */
        REDIRECT_REJECTED("error.invitation.keycloakRedirectRejected"),
        /** Keycloak konnte die E-Mail nicht senden (SMTP des Realms). */
        EMAIL_FAILED("error.invitation.keycloakEmailFailed");

        private final String errorKey;

        Reason(String errorKey) {
            this.errorKey = errorKey;
        }

        public String errorKey() {
            return errorKey;
        }
    }

    private final Reason reason;

    public KeycloakUnavailableException(Throwable cause) {
        this(Reason.UNREACHABLE, cause);
    }

    public KeycloakUnavailableException(Reason reason, Throwable cause) {
        super(HttpStatus.SERVICE_UNAVAILABLE, ProblemTypes.type("keycloak-unavailable"), reason.errorKey());
        this.reason = reason;
        initCause(cause);
    }

    public Reason reason() {
        return reason;
    }
}
