package app.gymprint.rival.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Kontrahenten-Modus (#115). */
public final class RivalErrors {

    public static final URI CONSENT_REQUIRED = ProblemTypes.type("rival-consent-required");
    public static final URI CONSENT_OUTDATED = ProblemTypes.type("rival-consent-outdated");
    public static final URI EXCLUDED = ProblemTypes.type("rival-excluded");
    public static final URI PAUSED = ProblemTypes.type("rival-paused");

    private RivalErrors() {}

    /** Keine Einwilligung (nie erteilt oder widerrufen): Der Modus lässt sich erst nach den drei Schritten nutzen. */
    static GymprintException consentRequired() {
        return new GymprintException(HttpStatus.FORBIDDEN, CONSENT_REQUIRED, "error.rival.consentRequired");
    }

    /** Die Einwilligung gilt einer älteren Fassung, oder die Person hat einer älteren Fassung zugestimmt. */
    static GymprintException consentOutdated() {
        return new GymprintException(HttpStatus.CONFLICT, CONSENT_OUTDATED, "error.rival.consentOutdated");
    }

    /** Von der Administration ausgeschlossen (FA-RIVAL-21). */
    static GymprintException excluded() {
        return new GymprintException(HttpStatus.FORBIDDEN, EXCLUDED, "error.rival.excluded");
    }

    /** Modus ausgeschaltet: nichts hinaus, nichts herein (FA-RIVAL-20). */
    static GymprintException paused() {
        return new GymprintException(HttpStatus.CONFLICT, PAUSED, "error.rival.paused");
    }
}
