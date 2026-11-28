package app.gymprint.exercise;

import app.gymprint.exercise.service.ExerciseUsage;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/**
 * Verwendung von Übungen im Test, bis Pläne (#58) die erste echte {@link ExerciseUsage} liefern. Tests markieren eine
 * Übung einer Person als verwendet; alle anderen Übungen sind frei.
 */
@Component
public class FakeExerciseUsage implements ExerciseUsage {

    private final Map<String, ExerciseUse> used = new ConcurrentHashMap<>();

    public void markUsed(UUID exerciseId, UUID ownerId, ExerciseUse use) {
        used.put(exerciseId + "/" + ownerId, use);
    }

    public void clear(UUID exerciseId, UUID ownerId) {
        used.remove(exerciseId + "/" + ownerId);
    }

    /** Nutzung über alle Personen, für die Reihenfolge der Prüfliste (#57). */
    private final Map<UUID, Long> counts = new ConcurrentHashMap<>();

    public void setCount(UUID exerciseId, long count) {
        counts.put(exerciseId, count);
    }

    @Override
    public long countUses(UUID exerciseId) {
        return counts.getOrDefault(exerciseId, 0L);
    }

    @Override
    public Map<UUID, Long> countAllUses() {
        return Map.copyOf(counts);
    }

    @Override
    public List<ExerciseUse> uses(UUID exerciseId, UUID ownerId) {
        ExerciseUse use = used.get(exerciseId + "/" + ownerId);
        return use == null ? List.of() : List.of(use);
    }
}
