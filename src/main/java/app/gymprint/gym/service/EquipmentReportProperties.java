package app.gymprint.gym.service;

import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Pflege nebenbei unter {@code gymprint.gym.reports} (#87, ADR 0060, docs/03 B4 „Gym-Pflege“).
 *
 * @param effectiveAfter Wartezeit, nach der eine Meldung ohne Widerspruch für alle wirksam wird (Startwert 48 Stunden)
 * @param unverifiedAfter so lange nicht bestätigte Geräte tragen „ungeprüft“ (FA-GYM-12, Startwert 90 Tage)
 * @param questionAfter so lange nicht bestätigte Geräte kommen für „Stimmt das noch?“ in Frage (FA-GYM-11)
 * @param cron Zeitplan des Laufs, der fällige Meldungen wirksam macht (stündlich); {@code -} schaltet ihn ab
 */
@Validated
@ConfigurationProperties("gymprint.gym.reports")
public record EquipmentReportProperties(@NotNull Duration effectiveAfter, @NotNull Duration unverifiedAfter, @NotNull Duration questionAfter, @NotNull String cron) {}
