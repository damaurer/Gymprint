package app.gymprint.gym.service;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Schwellen der Auffälligkeitserkennung unter {@code gymprint.gym.anomalies} (#88, ADR 0061, docs/02 §3.7.11).
 *
 * @param window Zeitfenster für „viele Entfernungen oder Defektmeldungen einer Person“
 * @param removals so viele Entfernungen (auch als Meldung „nicht mehr da“) einer Person im Fenster ergeben einen Prüfpunkt
 * @param defects so viele Meldungen „defekt“ einer Person im Fenster ergeben einen Prüfpunkt
 * @param bulkShare Anteil des Bestands eines Gyms, der an einem Tag (letzte 24 Stunden) geändert wurde
 * @param bulkMinEquipment erst ab so vielen Geräten zählt der Anteil (kleine Gyms ändern sich schnell ganz)
 * @param flipFlopWindow Zeitfenster für „wiederholtes Hin- und Herändern desselben Werts“
 * @param flipFlops so oft muss ein Wert eines Geräts im Fenster auf einen früheren Stand zurückspringen
 */
@Validated
@ConfigurationProperties("gymprint.gym.anomalies")
public record GymAnomalyProperties(
    @NotNull Duration window,
    @Min(1) int removals,
    @Min(1) int defects,
    @DecimalMin("0.01") @DecimalMax("1.0") double bulkShare,
    @Min(1) int bulkMinEquipment,
    @NotNull Duration flipFlopWindow,
    @Min(1) int flipFlops
) {}
