package app.gymprint.gym.service;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Einstellungen der Gyms unter {@code gymprint.gym} (#80, docs/03 Konfiguration „Gym-Erkennung“ und „Gym-Pflege“).
 *
 * @param dailyChangeLimit Gym-Änderungen je Person und Tag (UTC); die nächste ergibt 429
 * @param duplicateNameThreshold Mindestähnlichkeit der Namen für einen Dublettenkandidaten (Trigramme, 0 bis 1)
 * @param duplicateRadiusMeters Gleich benannte Gyms bis zu dieser Entfernung gelten als Kandidaten
 * @param coordinateDecimals Nachkommastellen, auf die übermittelte Koordinaten gerundet werden
 * @param nearbyMaxRadiusMeters Größter Umkreis einer Umkreisabfrage einschließlich Ortungsgenauigkeit
 * @param nearbyMaxResults Höchstzahl Gyms einer Umkreisabfrage
 */
@Validated
@ConfigurationProperties("gymprint.gym")
public record GymProperties(
    @Min(1) int dailyChangeLimit,
    @DecimalMin("0.1") @DecimalMax("1.0") double duplicateNameThreshold,
    @Min(1) @Max(5000) int duplicateRadiusMeters,
    @Min(2) @Max(6) int coordinateDecimals,
    @Min(100) @Max(50_000) int nearbyMaxRadiusMeters,
    @Min(1) @Max(100) int nearbyMaxResults
) {}
