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
    public static final URI PAIRING_EXPIRED = ProblemTypes.type("rival-pairing-expired");
    public static final URI PAIRING_DEADLINE = ProblemTypes.type("rival-pairing-deadline");
    public static final URI PAIRING_UNAVAILABLE = ProblemTypes.type("rival-pairing-unavailable");
    public static final URI PAIRING_DISPLAY_ENDED = ProblemTypes.type("rival-pairing-display-ended");
    public static final URI LIMIT_REACHED = ProblemTypes.type("rival-limit-reached");
    public static final URI REACTION_LIMIT = ProblemTypes.type("rival-reaction-limit");
    public static final URI REACTION_TEMPLATE = ProblemTypes.type("rival-reaction-template");
    public static final URI REPORT_LIMIT = ProblemTypes.type("rival-report-limit");
    public static final URI TEMPLATE_CONFLICT = ProblemTypes.type("rival-template-conflict");
    public static final URI REPORT_CLOSED = ProblemTypes.type("rival-report-closed");
    public static final URI ALREADY_CONNECTED = ProblemTypes.type("rival-already-connected");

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

    /** Code abgelaufen, schon verwendet oder unbekannt (#116): „Code abgelaufen – neu scannen“. */
    static GymprintException pairingExpired() {
        return new GymprintException(HttpStatus.GONE, PAIRING_EXPIRED, "error.rival.pairingExpired");
    }

    /** Die 2 Minuten zum Bestätigen sind vorbei (#116): „Zeit abgelaufen – noch einmal versuchen“. */
    static GymprintException pairingDeadline() {
        return new GymprintException(HttpStatus.GONE, PAIRING_DEADLINE, "error.rival.pairingDeadline");
    }

    /**
     * Verbinden ist nicht möglich (#116): Blockierung, Ausschluss oder Modus der Gegenseite, die eigene Person. Der Grund
     * bleibt bewusst offen, damit eine Blockierung nicht erkennbar wird.
     */
    static GymprintException pairingUnavailable() {
        return new GymprintException(HttpStatus.CONFLICT, PAIRING_UNAVAILABLE, "error.rival.pairingUnavailable");
    }

    /** Die Anzeige des eigenen Codes ist vorbei (5 Minuten oder eingelöst): „Antippen zum Fortsetzen“. */
    static GymprintException displayEnded() {
        return new GymprintException(HttpStatus.CONFLICT, PAIRING_DISPLAY_ENDED, "error.rival.displayEnded");
    }

    /** Höchstzahl der Kontrahenten auf einer Seite erreicht (FA-RIVAL-19). */
    static GymprintException limitReached() {
        return new GymprintException(HttpStatus.CONFLICT, LIMIT_REACHED, "error.rival.limitReached");
    }

    /** Beide sind schon verbunden. */
    static GymprintException alreadyConnected() {
        return new GymprintException(HttpStatus.CONFLICT, ALREADY_CONNECTED, "error.rival.alreadyConnected");
    }

    /**
     * Mehr als die erlaubten Reaktionen je Stunde (429 mit {@code Retry-After}); über die Warteschlange sendet der
     * Client später mit neuem Schlüssel erneut ({@code RETRY_LATER_ERRORS}).
     */
    static GymprintException reactionLimit(long retryAfterSeconds) {
        return new GymprintException(HttpStatus.TOO_MANY_REQUESTS, REACTION_LIMIT, "error.rival.reactionLimit") {
            @Override
            public Long getRetryAfterSeconds() {
                return Math.max(1, retryAfterSeconds);
            }
        };
    }

    /** Unbekannte, inaktive oder nicht zum Anlass passende Vorlage (400). */
    static GymprintException reactionTemplate() {
        return new GymprintException(HttpStatus.BAD_REQUEST, REACTION_TEMPLATE, "error.rival.reactionTemplate");
    }

    /** Zu viele Meldungen an einem Tag (429), gegen Missbrauch der Meldung selbst. */
    static GymprintException reportLimit() {
        return new GymprintException(HttpStatus.TOO_MANY_REQUESTS, REPORT_LIMIT, "error.rival.reportLimit");
    }

    /** Vorlage mit fehlender oder zu langer Fassung (400 mit {@code field}, z. B. {@code deFemale}). */
    static GymprintException templateInvalid(String field) {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.rival.templateInvalid") {
            @Override
            public java.util.Map<String, Object> getProperties() {
                return java.util.Map.of("field", field);
            }
        };
    }

    /** Die letzte aktive Vorlage eines Anlasses lässt sich nicht abschalten oder löschen (409). */
    static GymprintException templateLastActive() {
        return new GymprintException(HttpStatus.CONFLICT, TEMPLATE_CONFLICT, "error.rival.templateLastActive");
    }

    /** Eine schon verwendete Vorlage bleibt (FA-RIVAL-14); abschalten statt löschen (409). */
    static GymprintException templateInUse() {
        return new GymprintException(HttpStatus.CONFLICT, TEMPLATE_CONFLICT, "error.rival.templateInUse");
    }

    /** Die neue Reihenfolge nennt nicht genau die Vorlagen des Anlasses (409, neu laden). */
    static GymprintException templateOrder() {
        return new GymprintException(HttpStatus.CONFLICT, TEMPLATE_CONFLICT, "error.rival.templateOrder");
    }

    /** Die Meldung ist schon geschlossen (409). */
    static GymprintException reportClosed() {
        return new GymprintException(HttpStatus.CONFLICT, REPORT_CLOSED, "error.rival.reportClosed");
    }
}
