package app.gymprint.account.keycloak;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Zu der E-Mail gibt es schon ein Konto im Realm (#46). */
public class KeycloakUserExistsException extends GymprintException {

    public KeycloakUserExistsException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("account-exists"), "error.invitation.accountExists");
    }
}
