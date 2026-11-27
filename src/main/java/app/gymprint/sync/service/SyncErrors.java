package app.gymprint.sync.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Synchronisation (#48); Schlüssel unter {@code error.sync.*} in {@code public/i18n}. */
public final class SyncErrors {

    public static final URI UNKNOWN_ENTITY = ProblemTypes.type("sync-unknown-entity");
    public static final URI UNKNOWN_FIELD = ProblemTypes.type("sync-unknown-field");
    public static final URI OPERATION_NOT_ALLOWED = ProblemTypes.type("sync-operation-not-allowed");
    public static final URI DEPENDENCY_FAILED = ProblemTypes.type("sync-dependency-failed");
    public static final URI DELETED = ProblemTypes.type("sync-deleted");

    private SyncErrors() {}

    static GymprintException unknownEntity() {
        return new GymprintException(HttpStatus.BAD_REQUEST, UNKNOWN_ENTITY, "error.sync.unknownEntity");
    }

    public static GymprintException unknownField() {
        return new GymprintException(HttpStatus.BAD_REQUEST, UNKNOWN_FIELD, "error.sync.unknownField");
    }

    public static GymprintException operationNotAllowed() {
        return new GymprintException(HttpStatus.BAD_REQUEST, OPERATION_NOT_ALLOWED, "error.sync.operationNotAllowed");
    }
}
