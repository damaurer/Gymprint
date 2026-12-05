package app.gymprint.gym.service;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Geokodierung über den selbst betriebenen Photon-Dienst unter {@code gymprint.geo} (#81, docs/03 Konfiguration
 * „Geokodierung“, ADR 0054).
 *
 * @param photonUrl Adresse von Photon im internen Netz, z. B. {@code http://photon:2322}; leer = keine Geokodierung
 *     (Vorschläge ergeben 503, die Eingabe von Hand bleibt)
 * @param timeout Höchstdauer einer Anfrage an Photon (Verbindung und Antwort)
 * @param countries Länder, aus denen Ergebnisse kommen dürfen (ISO 3166-1 alpha-2, groß)
 * @param bbox Begrenzung der Suche als {@code minLon,minLat,maxLon,maxLat}
 * @param maxResults Höchstzahl Vorschläge je Anfrage
 * @param biasDecimals Nachkommastellen des Standorts für die Sortierung nach Nähe (2 ≈ 1 km)
 * @param failureThreshold Fehlschläge in Folge, nach denen der Ausfallschutz Anfragen sofort ablehnt
 * @param openDuration So lange lehnt der Ausfallschutz ab, bevor eine Probeanfrage durchgeht
 * @param backfillBatchSize Gyms je Lauf, deren fehlende Koordinaten aus der Adresse ermittelt werden
 * @param backfillMaxAttempts Versuche je Gym; danach bleibt es ohne Koordinaten, bis sich die Adresse ändert
 * @param backfillInitialDelay Abstand nach dem ersten Fehlschlag; verdoppelt sich je Versuch
 * @param backfillMaxDelay Größter Abstand zwischen zwei Versuchen
 */
@Validated
@ConfigurationProperties("gymprint.geo")
public record GeoProperties(
    URI photonUrl,
    @NotNull Duration timeout,
    @NotEmpty List<@Pattern(regexp = "[A-Z]{2}") String> countries,
    @NotNull @Pattern(regexp = "-?\\d+(\\.\\d+)?(,-?\\d+(\\.\\d+)?){3}") String bbox,
    @Min(1) @Max(10) int maxResults,
    @Min(1) @Max(4) int biasDecimals,
    @Min(1) int failureThreshold,
    @NotNull Duration openDuration,
    @Min(1) @Max(500) int backfillBatchSize,
    @Min(1) @Max(100) int backfillMaxAttempts,
    @NotNull Duration backfillInitialDelay,
    @NotNull Duration backfillMaxDelay
) {
    public GeoProperties {
        countries = countries == null ? List.of() : List.copyOf(countries);
        if (photonUrl != null && photonUrl.toString().isBlank()) {
            photonUrl = null;
        }
    }

    public boolean enabled() {
        return photonUrl != null;
    }

    /** Liegt ein Punkt in der Begrenzung? */
    public boolean contains(double latitude, double longitude) {
        String[] parts = bbox.split(",");
        return longitude >= Double.parseDouble(parts[0]) &&
            latitude >= Double.parseDouble(parts[1]) &&
            longitude <= Double.parseDouble(parts[2]) &&
            latitude <= Double.parseDouble(parts[3]);
    }
}
