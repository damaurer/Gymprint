package app.gymprint.settings.service;

import app.gymprint.settings.domain.UserExerciseSetting;
import app.gymprint.settings.repository.UserExerciseSettingRepository;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Übungseinstellungen für andere Module (#107, FA-SET-EX-06): Erfassungsart, Satzzahl und Pause je Übung, wie die
 * Person sie gespeichert hat. Der Programmvorschlag übernimmt die Erfassungsart und nimmt Satzzahl und Pause als Fakt.
 */
@Service
public class ExerciseSettingsQuery {

    private final UserExerciseSettingRepository settings;

    ExerciseSettingsQuery(UserExerciseSettingRepository settings) {
        this.settings = settings;
    }

    /** Gespeicherte Werte je Übung; Felder ohne Einstellung leer. */
    public record ExerciseDefaults(String trackingType, Integer setCount, Integer restSeconds) {}

    @Transactional(readOnly = true)
    public Map<UUID, ExerciseDefaults> defaults(UUID ownerId) {
        Map<UUID, ExerciseDefaults> result = new LinkedHashMap<>();
        for (UserExerciseSetting setting : settings.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            if (setting.getExerciseId() != null) {
                result.put(
                    setting.getExerciseId(),
                    new ExerciseDefaults(setting.getTrackingType() == null ? null : setting.getTrackingType().wire(), setting.getSetCount(), setting.getRestSeconds())
                );
            }
        }
        return result;
    }
}
