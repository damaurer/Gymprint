package app.gymprint.program.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Programms (#106). */
public final class ProgramErrors {

    public static final URI NO_PROGRAM = ProblemTypes.type("program-missing");

    public static final URI PROPOSAL_LIMIT = ProblemTypes.type("program-proposal-limit");

    public static final URI PROPOSAL_CLOSED = ProblemTypes.type("program-proposal-closed");

    public static final URI PROPOSAL_EXPIRED = ProblemTypes.type("program-proposal-expired");

    public static final URI PROPOSAL_OUTDATED = ProblemTypes.type("program-proposal-outdated");

    public static final URI PROPOSAL_MANUAL_CHANGES = ProblemTypes.type("program-proposal-manual-changes");

    public static final URI PROPOSAL_RUNNING = ProblemTypes.type("program-proposal-running");

    public static final URI PROPOSAL_MIX = ProblemTypes.type("program-proposal-mix");

    public static final URI VERSION_ACTIVE = ProblemTypes.type("program-version-active");

    public static final URI VERSION_NOT_RESTORABLE = ProblemTypes.type("program-version-not-restorable");

    private ProgramErrors() {}

    /** Rückkehr zur Version, die schon gilt (#110). */
    static GymprintException versionActive() {
        return new GymprintException(HttpStatus.CONFLICT, VERSION_ACTIVE, "error.program.versionActive");
    }

    /** Version ohne gespeicherten Inhalt (vor #110), aus einem anderen Programm oder ohne verwendbare Übungen. */
    static GymprintException versionNotRestorable() {
        return new GymprintException(HttpStatus.CONFLICT, VERSION_NOT_RESTORABLE, "error.program.versionNotRestorable");
    }

    /** Vorschlag ist nicht mehr offen (angenommen, abgelehnt, ersetzt, in Erstellung oder fehlgeschlagen, #108). */
    static GymprintException proposalClosed() {
        return new GymprintException(HttpStatus.CONFLICT, PROPOSAL_CLOSED, "error.program.proposalClosed");
    }

    /** Gültigkeit abgelaufen (FA-PROG-15): die bisherige Version bleibt. */
    static GymprintException proposalExpired() {
        return new GymprintException(HttpStatus.CONFLICT, PROPOSAL_EXPIRED, "error.program.proposalExpired");
    }

    /** Grundlage passt nicht mehr (anderes Programm, Übung nicht mehr verwendbar oder ausführbar): neuen Vorschlag anfordern. */
    static GymprintException proposalOutdated(java.util.UUID changeId) {
        return withProperties(HttpStatus.CONFLICT, PROPOSAL_OUTDATED, "error.program.proposalOutdated", changeId == null ? Map.of() : Map.of("changeId", changeId));
    }

    /** Das Programm wurde nach dem Vorschlag selbst geändert; Annahme erst nach Bestätigung (docs/02 §3.7.9). */
    static GymprintException proposalManualChanges(int count) {
        return withProperties(HttpStatus.CONFLICT, PROPOSAL_MANUAL_CHANGES, "error.program.proposalManualChanges", Map.of("manualChanges", count));
    }

    /**
     * Teilannahme ergibt kein gültiges Programm (docs/02 §3.7.9): {@code changeId} ist die Änderung, die dafür
     * angenommen bzw. behalten werden muss, {@code problem} {@code empty_day}, {@code duplicate} oder {@code day}.
     */
    static GymprintException proposalMix(java.util.UUID changeId, String problem) {
        return withProperties(HttpStatus.CONFLICT, PROPOSAL_MIX, "error.program.proposalMix", Map.of("changeId", changeId, "problem", problem));
    }

    private static GymprintException withProperties(HttpStatus status, URI type, String key, Map<String, Object> properties) {
        return new GymprintException(status, type, key) {
            @Override
            public Map<String, Object> getProperties() {
                return properties;
            }
        };
    }

    /** Zu viele angeforderte Vorschläge heute (#107, FR-32). */
    static GymprintException proposalLimit() {
        return new GymprintException(HttpStatus.TOO_MANY_REQUESTS, PROPOSAL_LIMIT, "error.program.proposalLimit");
    }

    /** Ein Vorschlag wird gerade erstellt; „Jetzt aktualisieren“ erst danach (FA-PROG-07a). */
    static GymprintException proposalRunning() {
        return new GymprintException(HttpStatus.CONFLICT, PROPOSAL_RUNNING, "error.program.proposalRunning");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    /** Ohne aktives Programm (z. B. Wochenplan ändern). */
    static GymprintException noProgram() {
        return new GymprintException(HttpStatus.CONFLICT, NO_PROGRAM, "error.program.missing");
    }
}
