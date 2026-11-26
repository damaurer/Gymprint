package app.gymprint.exercise;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/**
 * Verweise auf Übungen im Test, bis Pläne (#59) den ersten echten {@link ExerciseMergeParticipant} liefern: ein
 * „Plan“ je Schlüssel, der auf eine Übung zeigt. Beim Zusammenführen hängt er die Verweise um wie ein echtes Modul.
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
