package app.gymprint.web.rest.errors;

/**
 * Ein Feldfehler in einer Validierungsantwort.
 *
 * @param field Feldname wie im Request, z. B. {@code text} oder {@code sets[2].weight}
 * @param errorKey i18n-Schlüssel, z. B. {@code error.field.notBlank}
 */
public record FieldError(String field, String errorKey) {}
