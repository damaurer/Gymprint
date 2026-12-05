package app.gymprint.settings.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.domain.UserExerciseSetting;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.settings.repository.UserExerciseSettingRepository;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.web.rest.errors.GymprintException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Übungs- und Geräteeinstellungen (#71): Export ohne Eigentümer, ID und Feld-Uhren (die ID ergibt
 * sich aus Person und Übung). Der Import legt Einstellungen nur an, wenn es für die Übung noch keine gibt; eine alte
 * Sicherung überschreibt also nichts. Nicht verwendbare Übungen und ungültige Werte zählen als Konflikt.
 */
@Component
class ExerciseSettingDataContributor implements UserDataContributor {

    static final String SECTION = "exerciseSettings";
    static final String EXERCISE_TYPE = "exerciseSetting";
    static final String EQUIPMENT_TYPE = "equipmentSetting";

    private final UserExerciseSettingRepository exerciseSettings;
    private final UserEquipmentSettingRepository equipmentSettings;
    private final ExerciseSettingSyncHandler exerciseHandler;
    private final EquipmentSettingSyncHandler equipmentHandler;
    private final ExerciseService exercises;

    ExerciseSettingDataContributor(
        UserExerciseSettingRepository exerciseSettings,
        UserEquipmentSettingRepository equipmentSettings,
        ExerciseSettingSyncHandler exerciseHandler,
        EquipmentSettingSyncHandler equipmentHandler,
        ExerciseService exercises
    ) {
        this.exerciseSettings = exerciseSettings;
        this.equipmentSettings = equipmentSettings;
        this.exerciseHandler = exerciseHandler;
        this.equipmentHandler = equipmentHandler;
        this.exercises = exercises;
    }

    /** Übungseinstellung im Export; Feldnamen wie im Sync-Protokoll. */
    record ExerciseSettingRecord(
        UUID exerciseId,
        String trackingType,
        Map<String, Object> params,
        Integer setCount,
        Integer restSeconds,
        String source,
        String changedAt
    ) {
        Map<String, Object> fields() {
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("trackingType", trackingType);
            fields.put("params", params);
            fields.put("setCount", setCount);
            fields.put("restSeconds", restSeconds);
            fields.put("source", source);
            fields.put("changedAt", changedAt);
            return fields;
        }

        ExerciseSettingRecord resolved(ImportIds ids) {
            return new ExerciseSettingRecord(ids.resolve(exerciseId), trackingType, params, setCount, restSeconds, source, changedAt);
        }
    }

    /** Geräteeinstellungen im Export; Gym leer = „ohne Gym“, sonst je Gym (#86). */
    record EquipmentSettingRecord(UUID exerciseId, UUID gymId, List<Map<String, String>> entries, String changedAt) {
        EquipmentSettingRecord resolved(ImportIds ids) {
            return new EquipmentSettingRecord(ids.resolve(exerciseId), ids.resolve(gymId), entries, changedAt);
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.EXERCISE_SETTINGS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(UserExerciseSetting.class, UserEquipmentSetting.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        exerciseSettings.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(setting -> writer.write(EXERCISE_TYPE, exerciseRecord(setting)));
        equipmentSettings.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(setting -> writer.write(EQUIPMENT_TYPE, equipmentRecord(setting)));
    }

    private ExerciseSettingRecord exerciseRecord(UserExerciseSetting setting) {
        Map<String, Object> fields = exerciseHandler.fieldsOfSetting(setting);
        @SuppressWarnings("unchecked")
        Map<String, Object> params = (Map<String, Object>) fields.get("params");
        return new ExerciseSettingRecord(
            setting.getExerciseId(),
            (String) fields.get("trackingType"),
            params,
            setting.getSetCount(),
            setting.getRestSeconds(),
            (String) fields.get("source"),
            (String) fields.get("changedAt")
        );
    }

    private EquipmentSettingRecord equipmentRecord(UserEquipmentSetting setting) {
        Map<String, Object> fields = equipmentHandler.fieldsOfSetting(setting);
        @SuppressWarnings("unchecked")
        List<Map<String, String>> entries = (List<Map<String, String>>) fields.get("entries");
        return new EquipmentSettingRecord(setting.getExerciseId(), setting.getGymId(), entries, (String) fields.get("changedAt"));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (ExerciseSettingRecord file : reader.read(EXERCISE_TYPE, ExerciseSettingRecord.class)) {
            ExerciseSettingRecord record = file.resolved(reader.ids());
            if (!usable(ownerId, record.exerciseId())) {
                conflicts++;
                continue;
            }
            Optional<UserExerciseSetting> current = exerciseSettings
                .findAllByOwnerIdAndExerciseId(ownerId, record.exerciseId())
                .stream()
                .findFirst();
            if (current.isPresent()) {
                if (exerciseRecord(current.get()).equals(record)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            try {
                exerciseHandler.create(ownerId, record.exerciseId(), record.fields(), FieldClocks.empty());
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            created++;
        }
        for (EquipmentSettingRecord file : reader.read(EQUIPMENT_TYPE, EquipmentSettingRecord.class)) {
            EquipmentSettingRecord record = file.resolved(reader.ids());
            if (!usable(ownerId, record.exerciseId()) || (record.gymId() != null && !equipmentHandler.gymReadable(ownerId, record.gymId()))) {
                conflicts++;
                continue;
            }
            Optional<UserEquipmentSetting> current = equipmentSettings
                .findAllByOwnerIdAndExerciseId(ownerId, record.exerciseId())
                .stream()
                .filter(setting -> Objects.equals(setting.getGymId(), record.gymId()))
                .findFirst();
            if (current.isPresent()) {
                if (equipmentRecord(current.get()).equals(record)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("entries", record.entries());
            fields.put("changedAt", record.changedAt());
            try {
                equipmentHandler.create(ownerId, record.exerciseId(), record.gymId(), fields, FieldClocks.empty());
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            created++;
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    private boolean usable(UUID ownerId, UUID exerciseId) {
        return exerciseId != null && exercises.referenceable(ownerId, exerciseId).map(exerciseId::equals).orElse(false);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        exerciseSettings.deleteAllByOwnerId(ownerId);
        equipmentSettings.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return exerciseSettings.countByOwnerId(ownerId) + equipmentSettings.countByOwnerId(ownerId);
    }
}
