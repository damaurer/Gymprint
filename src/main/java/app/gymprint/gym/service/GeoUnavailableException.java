package app.gymprint.gym.service;

import app.gymprint.web.rest.errors.GymprintException;
import org.springframework.http.HttpStatus;

/**
 * Geokodierung nicht verfügbar (#81): Photon ist nicht eingerichtet, nicht erreichbar, zu langsam, antwortet mit einem
 * Fehler, oder der Ausfallschutz lehnt ab. Am Endpunkt 503 {@code geo-unavailable}; der Client wechselt still auf die
 * Eingabe von Hand. Trägt bewusst keine Ursache: Die Adresse an Photon enthält Suchtext und Koordinaten (TNFA-05).
 */
public class GeoUnavailableException extends GymprintException {

    private final String reason;

    public GeoUnavailableException(String reason) {
        super(HttpStatus.SERVICE_UNAVAILABLE, GymErrors.GEO_UNAVAILABLE, "error.geo.unavailable");
        this.reason = reason;
    }

    /** Kurzer, fester Grund für Metriken: {@code disabled}, {@code open}, {@code timeout}, {@code io}, {@code status}, {@code response}. */
    public String reason() {
        return reason;
    }
}
