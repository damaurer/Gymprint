package app.gymprint.gym.service;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

/**
 * Ausfallschutz vor Photon (#81, ADR 0054): Nach {@code failureThreshold} Fehlschlägen in Folge lehnt er Anfragen für
 * {@code openDuration} sofort ab, damit Eingaben nicht jedes Mal auf den Timeout warten. Danach geht eine Probeanfrage
 * durch; gelingt sie, ist er wieder geschlossen, sonst wieder offen. Ein Zähler je Instanz genügt (ein Monolith).
 */
public class GeoCircuitBreaker {

    enum State {
        CLOSED,
        OPEN,
        HALF_OPEN,
    }

    private final Clock clock;
    private final int failureThreshold;
    private final Duration openDuration;

    private State state = State.CLOSED;
    private int failures;
    private Instant openedAt;

    public GeoCircuitBreaker(Clock clock, int failureThreshold, Duration openDuration) {
        this.clock = clock;
        this.failureThreshold = failureThreshold;
        this.openDuration = openDuration;
    }

    /** Darf eine Anfrage hinaus? Im halboffenen Zustand nur die eine Probeanfrage. */
    public synchronized boolean tryAcquire() {
        return switch (state) {
            case CLOSED -> true;
            case HALF_OPEN -> false;
            case OPEN -> {
                if (clock.instant().isBefore(openedAt.plus(openDuration))) {
                    yield false;
                }
                state = State.HALF_OPEN;
                yield true;
            }
        };
    }

    public synchronized void onSuccess() {
        state = State.CLOSED;
        failures = 0;
        openedAt = null;
    }

    public synchronized void onFailure() {
        failures++;
        if (state == State.HALF_OPEN || failures >= failureThreshold) {
            state = State.OPEN;
            openedAt = clock.instant();
        }
    }

    synchronized State state() {
        return state;
    }
}
