package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

/** Gleichzeitige Erneuerungen derselben Sitzung lösen das Refresh-Token nur einmal ein (#3442). */
class SingleFlightTest {

    private final SingleFlight<Integer> flights = new SingleFlight<>(Duration.ofMinutes(1), 100);

    @Test
    void parallelAndLaterCallsShareOneResult() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<Integer>> results = new ArrayList<>();
            for (int i = 0; i < 10; i++) {
                results.add(
                    pool.submit(() ->
                        flights.run("alt", () -> {
                            started.countDown();
                            await(release);
                            return calls.incrementAndGet();
                        })
                    )
                );
            }
            assertThat(started.await(5, TimeUnit.SECONDS)).isTrue();
            // Ein anderer Schlüssel wartet nicht mit
            assertThat(flights.run("anders", () -> 7)).isEqualTo(7);
            release.countDown();
            for (Future<Integer> result : results) {
                assertThat(result.get(5, TimeUnit.SECONDS)).isEqualTo(1);
            }
        }
        assertThat(flights.run("alt", calls::incrementAndGet)).isEqualTo(1);
    }

    @Test
    void failuresAreNotKept() {
        assertThatThrownBy(() ->
            flights.run("alt", () -> {
                throw new IllegalStateException("Keycloak gestört");
            })
        ).isInstanceOf(IllegalStateException.class);
        assertThat(flights.run("alt", () -> 1)).isEqualTo(1);
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await(5, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
