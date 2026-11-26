package app.gymprint.exercise;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/**
 * Weiteres Modul mit Verweisen auf Übungen im Test, neben den echten Plänen ({@code PlanExerciseUsage}): ein Verweis je
 * Schlüssel. Beim Zusammenführen hängt er die Verweise um wie ein echtes Modul; {@link #failOn} lässt das Umhängen
 * scheitern, um die gemeinsame Transaktion zu prüfen.
 */
@Component
public class FakeMergeParticipant implements ExerciseMergeParticipant {

    private final Map<String, UUID> references = new ConcurrentHashMap<>();
    private final Set<UUID> failOn = ConcurrentHashMap.newKeySet();

    public void reference(String plan, UUID exerciseId) {
        references.put(plan, exerciseId);
    }

    public UUID referenceOf(String plan) {
        return references.get(plan);
    }

    /** Lässt das Umhängen von dieser Übung scheitern, um die gemeinsame Transaktion zu prüfen. */
    public void failOn(UUID exerciseId) {
        failOn.add(exerciseId);
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        if (failOn.remove(fromExerciseId)) {
            throw new IllegalStateException("reassign failed");
        }
        long count = 0;
        for (Map.Entry<String, UUID> entry : references.entrySet()) {
            if (entry.getValue().equals(fromExerciseId)) {
                entry.setValue(toExerciseId);
                count++;
            }
        }
        return count;
    }
}
