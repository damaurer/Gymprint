package app.gymprint.account.service;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Kontolöschung (#52, docs/03 B8): Wiederholung, wenn Keycloak beim Löschen nicht erreichbar war.
 *
 * @param initialRetryDelay Abstand nach dem ersten gescheiterten Versuch; danach verdoppelt
 * @param maxRetryDelay größter Abstand zwischen zwei Versuchen
 * @param batchSize höchstens so viele fällige Löschungen je Lauf
 */
@Validated
@ConfigurationProperties(prefix = "gymprint.account-deletion")
public record AccountDeletionProperties(@NotNull Duration initialRetryDelay, @NotNull Duration maxRetryDelay, @Min(1) int batchSize) {
    /** Abstand nach dem {@code attempt}-ten gescheiterten Versuch (ab 1): 1, 2, 4, … bis {@link #maxRetryDelay}. */
    Duration delayAfter(int attempt) {
        int doublings = Math.min(Math.max(attempt - 1, 0), 30);
        Duration delay = initialRetryDelay.multipliedBy(1L << doublings);
        return delay.compareTo(maxRetryDelay) > 0 ? maxRetryDelay : delay;
    }
}
