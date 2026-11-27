package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymMergeStore;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/** Festes Gym, Favoriten und „zuletzt genutzt“ beim Zusammenführen zweier Gyms (#90). */
@Component
@Order(0)
class GymPreferenceMerge implements GymMergeParticipant {

    private final GymMergeStore store;
    private final GymPreferenceSyncHandler preferences;

    GymPreferenceMerge(GymMergeStore store, GymPreferenceSyncHandler preferences) {
        this.store = store;
        this.preferences = preferences;
    }

    @Override
    public long reassignGym(UUID fromGymId, UUID toGymId) {
        return store.preferenceOwners(fromGymId).stream().filter(owner -> preferences.reassignGym(owner, fromGymId, toGymId)).count();
    }
}
