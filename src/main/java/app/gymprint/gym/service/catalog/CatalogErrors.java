package app.gymprint.gym.service.catalog;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Gerätekatalogs (#132); Schlüssel unter {@code error.gym.catalog*}. */
public final class CatalogErrors {

    public static final URI IMPORT_INVALID = ProblemTypes.type("equipment-catalog-import-invalid");
    public static final URI IMPORT_OUTDATED = ProblemTypes.type("equipment-catalog-import-outdated");
    public static final URI MANUFACTURER_DUPLICATE = ProblemTypes.type("manufacturer-duplicate");

    private CatalogErrors() {}

    /** Datei passt zu keinem der drei Formate oder verletzt sie (400). */
    static GymprintException importInvalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, IMPORT_INVALID, "error.gym.catalogImportInvalid");
    }

    /** Seit der Vorschau hat sich der Katalog geändert; die Zahlen stimmen nicht mehr (409). */
    static GymprintException importOutdated() {
        return new GymprintException(HttpStatus.CONFLICT, IMPORT_OUTDATED, "error.gym.catalogImportOutdated");
    }

    /** Ein anderer Hersteller hat schon diesen Namen (409). */
    static GymprintException manufacturerDuplicate() {
        return new GymprintException(HttpStatus.CONFLICT, MANUFACTURER_DUPLICATE, "error.gym.manufacturerDuplicate");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    static GymprintException conflict() {
        return new GymprintException(HttpStatus.CONFLICT, ProblemTypes.CONFLICT, "error.conflict");
    }
}
