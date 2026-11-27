package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

/** Ausfallschutz (#96): öffnet nach Fehlschlägen in Folge, lässt nach der Wartezeit genau eine Probe durch. */
class AiCircuitBreakerTest {

    private Instant now = Instant.parse("2026-11-27T10:00:00Z");

    private final Clock clock = new Clock() {
        @Override
        public ZoneId getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return this;
        }

        @Override
        public Instant instant() {
            return now;
        }
    };

    @Test
    void opensAfterConsecutiveFailuresAndProbesOnce() {
        AiCircuitBreaker breaker = new AiCircuitBreaker(3, Duration.ofSeconds(30), clock);
        for (int i = 0; i < 2; i++) {
            assertThat(breaker.tryAcquire()).isTrue();
            breaker.onFailure();
        }
        assertThat(breaker.open()).isFalse();
        assertThat(breaker.tryAcquire()).isTrue();
        breaker.onFailure();
        assertThat(breaker.open()).isTrue();
        assertThat(breaker.tryAcquire()).isFalse();

        now = now.plusSeconds(31);
        assertThat(breaker.tryAcquire()).as("Probe").isTrue();
        assertThat(breaker.tryAcquire()).as("nur eine Probe zugleich").isFalse();
        breaker.onFailure();
        assertThat(breaker.tryAcquire()).as("Probe gescheitert: wieder offen").isFalse();

        now = now.plusSeconds(31);
        assertThat(breaker.tryAcquire()).isTrue();
        breaker.onSuccess();
        assertThat(breaker.open()).isFalse();
        assertThat(breaker.tryAcquire()).isTrue();
    }

    @Test
    void aSuccessResetsTheCount() {
        AiCircuitBreaker breaker = new AiCircuitBreaker(2, Duration.ofSeconds(30), clock);
        breaker.onFailure();
        breaker.onSuccess();
        breaker.onFailure();
        assertThat(breaker.open()).isFalse();
    }
}
