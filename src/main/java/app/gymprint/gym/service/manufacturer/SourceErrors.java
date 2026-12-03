package app.gymprint.gym.service.manufacturer;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Herstellerquellen (#133); Schlüssel unter {@code error.gym.source*}. */
public final class SourceErrors {

    public static final URI TARGET_NOT_ALLOWED = ProblemTypes.type("manufacturer-source-target-not-allowed");
    public static final URI TRIAL_MISSING = ProblemTypes.type("manufacturer-source-trial-missing");
    public static final URI FILE_INVALID = ProblemTypes.type("manufacturer-source-file-invalid");
    public static final URI RUNNING = ProblemTypes.type("manufacturer-source-running");
    public static final URI NOTHING_TO_CHECK = ProblemTypes.type("manufacturer-source-nothing-to-check");

    private SourceErrors() {}

    /** Ziel eines Datenfeeds steht nicht in der Freigabeliste (409, „Ziel nicht freigegeben“). */
    static GymprintException targetNotAllowed() {
        return new GymprintException(HttpStatus.CONFLICT, TARGET_NOT_ALLOWED, "error.gym.sourceTargetNotAllowed");
    }

    /** Aktivieren erst nach einem Probelauf mit den aktuellen Daten (409). */
    static GymprintException trialMissing() {
        return new GymprintException(HttpStatus.CONFLICT, TRIAL_MISSING, "error.gym.sourceTrialMissing");
    }

    /** Datei als Ganzes nicht lesbar (400); der Grund steht im Probelauf. */
    static GymprintException fileInvalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, FILE_INVALID, "error.gym.sourceFileInvalid");
    }

    /** Datei-Quelle ohne hochgeladene Datei (409). */
    static GymprintException nothingToCheck() {
        return new GymprintException(HttpStatus.CONFLICT, NOTHING_TO_CHECK, "error.gym.sourceNothingToCheck");
    }

    /** Es läuft schon eine Abfrage der Quelle (409, „Jetzt abfragen“ gesperrt). */
    static GymprintException running() {
        return new GymprintException(HttpStatus.CONFLICT, RUNNING, "error.gym.sourceRunning");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    static GymprintException conflict() {
        return new GymprintException(HttpStatus.CONFLICT, ProblemTypes.CONFLICT, "error.conflict");
    }
}
