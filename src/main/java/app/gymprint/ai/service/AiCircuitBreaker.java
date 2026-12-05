package app.gymprint.ai.service;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

/**
 * Ausfallschutz je Zweck (#96, TNFA-03): nach {@code threshold} Fehlschlägen in Folge lehnt er {@code openDuration}
 * lang sofort ab, danach lässt er eine Probeanfrage durch. Ein Erfolg schließt ihn wieder. Fällt der Anbieter aus,
 * bleibt die übrige App nutzbar, und Anfragen warten nicht erst auf Zeitlimits.
 */
final class AiCircuitBreaker {

    private final int threshold;
    private final Duration openDuration;
    private final Clock clock;

    private int failures;
    private Instant openUntil;
    private boolean probing;

    AiCircuitBreaker(int threshold, Duration openDuration, Clock clock) {
        this.threshold = Math.max(1, threshold);
        this.openDuration = openDuration;
        this.clock = clock;
    }

    /** Ob ein Aufruf jetzt erlaubt ist; im halb offenen Zustand genau einer. */
    synchronized boolean tryAcquire() {
        if (openUntil == null) {
            return true;
        }
        if (clock.instant().isBefore(openUntil) || probing) {
            return false;
        }
        probing = true;
        return true;
    }

    synchronized void onSuccess() {
        failures = 0;
        openUntil = null;
        probing = false;
    }

    synchronized void onFailure() {
        failures++;
        if (probing || failures >= threshold) {
            openUntil = clock.instant().plus(openDuration);
        }
        probing = false;
    }

    /** Der erlaubte Aufruf fand nicht statt (z. B. kein freier Platz); zählt weder als Erfolg noch als Fehler. */
    synchronized void cancel() {
        probing = false;
    }

    synchronized boolean open() {
        return openUntil != null && clock.instant().isBefore(openUntil);
    }
}
