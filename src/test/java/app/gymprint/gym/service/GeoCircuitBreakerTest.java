package app.gymprint.gym.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.test.MutableClock;
import java.time.Duration;
import org.junit.jupiter.api.Test;

/** Ausfallschutz vor Photon (#81): öffnet nach Fehlschlägen in Folge, lässt nach der Pause eine Probeanfrage durch. */
class GeoCircuitBreakerTest {

    private final MutableClock clock = new MutableClock();
    private final GeoCircuitBreaker breaker = new GeoCircuitBreaker(clock, 3, Duration.ofSeconds(30));

    @Test
    void opensAfterConsecutiveFailuresAndClosesAfterASuccessfulProbe() {
        breaker.onFailure();
        breaker.onFailure();
        breaker.onSuccess();
        breaker.onFailure();
        breaker.onFailure();
        assertThat(breaker.tryAcquire()).as("Erfolg dazwischen setzt zurück").isTrue();
        breaker.onFailure();
        assertThat(breaker.tryAcquire()).isFalse();

        clock.advance(Duration.ofSeconds(29));
        assertThat(breaker.tryAcquire()).isFalse();
        clock.advance(Duration.ofSeconds(1));
        assertThat(breaker.tryAcquire()).as("Probeanfrage").isTrue();
        assertThat(breaker.tryAcquire()).as("nur eine").isFalse();
        breaker.onSuccess();
        assertThat(breaker.state()).isEqualTo(GeoCircuitBreaker.State.CLOSED);
        assertThat(breaker.tryAcquire()).isTrue();
    }

    @Test
    void aFailedProbeOpensAgainForTheFullDuration() {
        for (int i = 0; i < 3; i++) {
            breaker.onFailure();
        }
        clock.advance(Duration.ofSeconds(30));
        assertThat(breaker.tryAcquire()).isTrue();
        breaker.onFailure();
        assertThat(breaker.state()).isEqualTo(GeoCircuitBreaker.State.OPEN);
        clock.advance(Duration.ofSeconds(29));
        assertThat(breaker.tryAcquire()).isFalse();
    }
}
