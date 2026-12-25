package app.gymprint.security;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

/**
 * Führt eine Arbeit je Schlüssel nur einmal aus: Gleichzeitige Aufrufe warten auf das erste Ergebnis, spätere bekommen es
 * bis zum Ablauf. Fehler gelten nur für die Wartenden, der nächste Aufruf versucht es neu. Der Stand liegt im Speicher
 * dieses einen Monolithen. Gewartet wird auf ein {@link CompletableFuture} statt in {@code Cache.get}, damit eine langsame
 * Abfrage keine anderen Schlüssel blockiert.
 */
final class SingleFlight<V> {

    private final Cache<String, CompletableFuture<V>> results;

    SingleFlight(Duration retention, long maximumSize) {
        this.results = Caffeine.newBuilder().expireAfterWrite(retention).maximumSize(maximumSize).build();
    }

    V run(String key, Supplier<V> work) {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> running = results.asMap().putIfAbsent(key, mine);
        if (running != null) {
            try {
                return running.join();
            } catch (CompletionException failed) {
                if (failed.getCause() instanceof RuntimeException cause) {
                    throw cause;
                }
                throw failed;
            }
        }
        try {
            V value = work.get();
            mine.complete(value);
            return value;
        } catch (RuntimeException | Error failed) {
            results.asMap().remove(key, mine);
            mine.completeExceptionally(failed);
            throw failed;
        }
    }
}
