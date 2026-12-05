package app.gymprint.program.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Programms (#106). */
public final class ProgramErrors {

    public static final URI NO_PROGRAM = ProblemTypes.type("program-missing");

    public static final URI PROPOSAL_LIMIT = ProblemTypes.type("program-proposal-limit");

    private ProgramErrors() {}

    /** Zu viele angeforderte Vorschläge heute (#107, FR-32). */
    static GymprintException proposalLimit() {
        return new GymprintException(HttpStatus.TOO_MANY_REQUESTS, PROPOSAL_LIMIT, "error.program.proposalLimit");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    /** Ohne aktives Programm (z. B. Wochenplan ändern). */
    static GymprintException noProgram() {
        return new GymprintException(HttpStatus.CONFLICT, NO_PROGRAM, "error.program.missing");
    }
}
