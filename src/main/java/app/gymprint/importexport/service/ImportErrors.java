package app.gymprint.importexport.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.util.Map;
import org.springframework.http.HttpStatus;

/** Fehler beim Import (#94); Meldungen ohne Inhalte aus der Datei (TNFA-05). */
public final class ImportErrors {

    private ImportErrors() {}

    /** Kein JSON, falscher Aufbau oder ungültige Kopfdaten. */
    public static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("import-file-invalid"), "error.import.invalid");
    }

    /** Ungültiger Wunsch zum Import, z. B. eine unbekannte Gewichtseinheit (#95). */
    public static GymprintException invalidOption() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("import-option-invalid"), "error.import.invalidOption");
    }

    /** Weder eine Gymprint-Sicherung noch ein anderes bekanntes Format. */
    public static GymprintException unknownFormat() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("import-format-unknown"), "error.import.unknownFormat");
    }

    /** Schemaversion neuer als diese App (Datei aus einer neueren Fassung) oder ungültig. */
    public static GymprintException unsupportedVersion(int supported) {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("import-version-unsupported"), "error.import.unsupportedVersion") {
            @Override
            public Map<String, Object> getProperties() {
                return Map.of("supportedVersion", supported);
            }
        };
    }

    /** Größer als {@link ImportProperties#maxSize()} oder mehr Datensätze als erlaubt. */
    public static GymprintException tooLarge(long maxBytes) {
        return new GymprintException(HttpStatus.CONTENT_TOO_LARGE, ProblemTypes.type("import-file-too-large"), "error.import.tooLarge") {
            @Override
            public Map<String, Object> getProperties() {
                return Map.of("maxBytes", maxBytes);
            }
        };
    }
}
