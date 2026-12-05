package app.gymprint.event;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Einstellungen der Zustellung unter {@code gymprint.events} (#64, ADR 0038).
 *
 * @param retryCron Zeitplan für das Nachholen nicht zugestellter Ereignisse, z. B. nach einem Neustart ({@code -}
 *     schaltet ab)
 * @param batchSize so viele fällige Ereignisse je Lauf
 * @param initialRetryDelay Abstand nach dem ersten Fehlschlag; verdoppelt sich bei jedem weiteren
 * @param maxRetryDelay größter Abstand zwischen zwei Versuchen
 * @param maxAttempts nach so vielen Fehlschlägen bleibt das Ereignis liegen (Metrik, Protokoll nur mit ID)
 * @param retention so lange bleiben zugestellte Ereignisse zur Nachverfolgung
 * @param cleanupCron Zeitplan für das Aufräumen zugestellter Ereignisse ({@code -} schaltet ab)
 */
@ConfigurationProperties("gymprint.events")
public record EventProperties(
    String retryCron,
    int batchSize,
    Duration initialRetryDelay,
    Duration maxRetryDelay,
    int maxAttempts,
    Duration retention,
    String cleanupCron
) {}
