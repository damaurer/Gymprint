package app.gymprint.web.rest.errors;

import java.net.URI;

/**
 * Stabile {@code type}-URIs der Problem Details (RFC 9457) und die zugehörigen i18n-Schlüssel, die der Client übersetzt
 * ({@code public/i18n/*.json}). Beide ändern sich nie, nur neue kommen dazu (ADR 0006).
 */
public final class ProblemTypes {

    /** Relativ zur Anwendung; die Dokumentation der Typen folgt in docs/02 §3.4. */
    public static final String BASE = "/problems/";

    public static final URI VALIDATION = type("validation");
    public static final URI NOT_FOUND = type("not-found");
    public static final URI CONFLICT = type("conflict");
    public static final URI UNAUTHORIZED = type("unauthorized");
    public static final URI FORBIDDEN = type("forbidden");
    public static final URI TOO_MANY_REQUESTS = type("too-many-requests");
    public static final URI BAD_REQUEST = type("bad-request");
    public static final URI INTERNAL = type("internal");
    /** Einwilligung in die aktuellen Datenschutzhinweise fehlt (#45); der Client leitet auf die Hinweise um. */
    public static final URI CONSENT_REQUIRED = type("consent-required");

    /** Name der Eigenschaft mit dem i18n-Schlüssel, z. B. {@code error.validation}. */
    public static final String ERROR_KEY = "errorKey";

    /** Name der Eigenschaft mit den Feldfehlern bei Validierungsfehlern. */
    public static final String FIELD_ERRORS = "fieldErrors";

    /** Name der Eigenschaft mit der Korrelations-ID der Anfrage. */
    public static final String CORRELATION_ID = "correlationId";

    private ProblemTypes() {}

    public static URI type(String slug) {
        return URI.create(BASE + slug);
    }
}
