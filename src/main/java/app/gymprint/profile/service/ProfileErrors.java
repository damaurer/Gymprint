package app.gymprint.profile.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Fitnessprofils (#105). */
public final class ProfileErrors {

    public static final URI HEALTH_CONSENT_REQUIRED = ProblemTypes.type("health-consent-required");
    public static final URI HEALTH_CONSENT_OUTDATED = ProblemTypes.type("health-consent-outdated");
    public static final URI EXERCISE_UNAVAILABLE = ProblemTypes.type("profile-exercise-unavailable");

    private ProfileErrors() {}

    /** Gesundheitsangaben ohne gültige Einwilligung: schon das Speichern ist eine Verarbeitung (NFA-10). */
    public static GymprintException healthConsentRequired() {
        return new GymprintException(HttpStatus.FORBIDDEN, HEALTH_CONSENT_REQUIRED, "error.profile.healthConsentRequired");
    }

    /** Die Einwilligung bezog sich auf einen älteren Text. */
    static GymprintException healthConsentOutdated() {
        return new GymprintException(HttpStatus.CONFLICT, HEALTH_CONSENT_OUTDATED, "error.profile.healthConsentOutdated");
    }

    static GymprintException exerciseUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, EXERCISE_UNAVAILABLE, "error.profile.exerciseUnavailable");
    }
}
