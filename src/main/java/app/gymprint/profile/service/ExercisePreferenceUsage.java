package app.gymprint.profile.service;

import app.gymprint.exercise.service.ExerciseDeletionListener;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.profile.domain.ExercisePreference;
import app.gymprint.profile.repository.ExercisePreferenceRepository;
import app.gymprint.profile.repository.ProfileStore;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Übungsvorlieben beim Löschen und Zusammenführen von Übungen (#105): Vorlieben verhindern das Löschen einer eigenen
 * Übung nicht, sie verschwinden mit ihr. Beim Zusammenführen ändert sich mit der Übung die abgeleitete ID: Die Vorliebe
 * zieht um, wenn die Person für das Ziel noch keine hat; sonst bleibt die des Ziels.
 */
@Component
class ExercisePreferenceUsage implements ExerciseMergeParticipant, ExerciseDeletionListener {

    private final ProfileStore store;
    private final ExercisePreferenceRepository preferences;
    private final ExercisePreferenceSyncHandler handler;

    ExercisePreferenceUsage(ProfileStore store, ExercisePreferenceRepository preferences, ExercisePreferenceSyncHandler handler) {
        this.store = store;
        this.preferences = preferences;
        this.handler = handler;
    }

    @Override
    public void beforeDelete(UUID ownerId, UUID exerciseId) {
        preferences.findAllByOwnerIdAndExerciseId(ownerId, exerciseId).forEach(handler::remove);
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        long changed = 0;
        for (UUID ownerId : store.ownersWithPreference(fromExerciseId)) {
            boolean targetHasPreference = !preferences.findAllByOwnerIdAndExerciseId(ownerId, toExerciseId).isEmpty();
            for (ExercisePreference preference : preferences.findAllByOwnerIdAndExerciseId(ownerId, fromExerciseId)) {
                handler.remove(preference);
                if (!targetHasPreference) {
                    handler.create(ownerId, toExerciseId, preference.getKind());
                }
                changed++;
            }
        }
        return changed;
    }
}
