package app.gymprint.gym.service;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Neuberechnung der ausführbaren Übungen unter {@code gymprint.gym.executability} (#85, ADR 0058, docs/03
 * Konfiguration „Gym-Pflege“).
 *
 * @param debounce Wartezeit nach einer Änderung, damit mehrere Änderungen an einem Gym eine Berechnung ergeben
 * @param batchSize Gyms je Stapel des Hintergrundlaufs (fällige, neue und nach Bibliotheksänderungen)
 * @param cron Zeitplan des Hintergrundlaufs; {@code -} schaltet ihn ab
 */
@Validated
@ConfigurationProperties("gymprint.gym.executability")
public record ExecutabilityProperties(@NotNull Duration debounce, @Min(1) @Max(10_000) int batchSize, @NotNull String cron) {}
