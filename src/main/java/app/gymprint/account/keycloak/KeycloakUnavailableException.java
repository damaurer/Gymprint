package app.gymprint.account.keycloak;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Keycloak ist nicht erreichbar oder lehnt den Service-Account ab; Einladungen gehen nur online (docs/02 §3.6). */
public class KeycloakUnavailableException extends GymprintException {

    public KeycloakUnavailableException(Throwable cause) {
        super(HttpStatus.SERVICE_UNAVAILABLE, ProblemTypes.type("keycloak-unavailable"), "error.invitation.keycloakUnavailable");
        initCause(cause);
    }
}
