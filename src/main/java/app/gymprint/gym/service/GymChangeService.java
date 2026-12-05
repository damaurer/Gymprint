package app.gymprint.gym.service;

import app.gymprint.gym.repository.EquipmentStore;
import java.time.Clock;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Änderungsverlauf der Gyms (#83, docs/02 §3.3 „GymChangeLog“, FA-GYM-32): Jede Änderung an einem Gym, einem Gym-Gerät
 * oder einem Gerätedatensatz schreibt hier, in der Transaktion der Änderung, Art, alten und neuen Wert (nur die
 * geänderten Felder) und intern die Person. Anzeige und Rückgängig folgen in #88; dafür reichen alte und neue Werte.
 *
 * <p>Der Verlauf steht nie im Log; er enthält keine Trainings- oder Standortinhalte, nur Gerätedaten.
 */
@Service
public class GymChangeService {

    /** Arten der Änderung (Schlüssel {@code gyms.history.kind.<art>} im Client, #88). */
    public static final String GYM_CREATED = "gym-created";
    public static final String MODEL_CREATED = "equipment-model-created";
    public static final String MODEL_CHANGED = "equipment-model-changed";
    public static final String MODEL_EXERCISES_ADDED = "equipment-model-exercises-added";
    /** Übung fiel weg, weil die eigene Übung mit dem Konto gelöscht wurde (ohne Person). */
    public static final String MODEL_EXERCISES_REMOVED = "equipment-model-exercises-removed";
    public static final String EQUIPMENT_ADDED = "equipment-added";
    public static final String EQUIPMENT_CHANGED = "equipment-changed";
    public static final String EQUIPMENT_REMOVED = "equipment-removed";
    public static final String EQUIPMENT_STATUS_CHANGED = "equipment-status-changed";
    /** Übung im Gym ergänzt oder ausgeschlossen (#85), alter und neuer Wert mit {@code kind}. */
    public static final String EXERCISE_OVERRIDE_SET = "exercise-override-set";
    /** Anpassung aufgehoben (#85). */
    public static final String EXERCISE_OVERRIDE_CLEARED = "exercise-override-cleared";

    private final EquipmentStore store;
    private final JsonMapper json;
    private final Clock clock;

    public GymChangeService(EquipmentStore store, JsonMapper json, Clock clock) {
        this.store = store;
        this.json = json;
        this.clock = clock;
    }

    /** Eine Änderung; {@code gymId} oder {@code modelId} ist gesetzt, alte bzw. neue Werte dürfen fehlen. */
    public record Change(UUID gymId, UUID modelId, UUID equipmentId, String kind, Map<String, Object> oldValue, Map<String, Object> newValue) {}

    @Transactional(propagation = Propagation.MANDATORY)
    public void record(UUID changedBy, Change change) {
        if (change.gymId() == null && change.modelId() == null) {
            throw new IllegalArgumentException("gymId or modelId");
        }
        store.insertChange(
            change.gymId(),
            change.modelId(),
            change.equipmentId(),
            changedBy,
            clock.instant(),
            change.kind(),
            change.oldValue() == null ? null : json.writeValueAsString(change.oldValue()),
            change.newValue() == null ? null : json.writeValueAsString(change.newValue())
        );
    }
}
