package app.gymprint.notification.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler von Web Push (#91); Schlüssel unter {@code error.push.*} in {@code public/i18n}. */
public final class PushErrors {

    private PushErrors() {}

    /** Kein VAPID-Schlüssel eingerichtet: Die App bietet Benachrichtigungen dann nicht an. */
    public static GymprintException unavailable() {
        return new GymprintException(HttpStatus.SERVICE_UNAVAILABLE, ProblemTypes.type("push-unavailable"), "error.push.unavailable");
    }

    /** Endpoint gehört zu keinem freigegebenen Push-Dienst. */
    public static GymprintException endpointNotAllowed() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("push-endpoint-not-allowed"), "error.push.endpointNotAllowed");
    }

    /** Schlüssel des Geräts sind keine gültigen Web-Push-Schlüssel. */
    public static GymprintException invalidKeys() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("push-invalid-keys"), "error.push.invalidKeys");
    }

    /** „Test senden“ ohne Gerät mit Benachrichtigungen. */
    public static GymprintException noDevices() {
        return new GymprintException(HttpStatus.CONFLICT, ProblemTypes.type("push-no-devices"), "error.push.noDevices");
    }
}
