package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/**
 * Das Erstgespräch passt nicht zum Schritt (#111): schon bestätigt oder abgebrochen, bestätigen ohne Zusammenfassung
 * oder die Antwort davor wird noch bearbeitet. 409.
 */
public class OnboardingClosedException extends GymprintException {

    public OnboardingClosedException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("onboarding-closed"), "error.ai.onboardingClosed");
    }
}
