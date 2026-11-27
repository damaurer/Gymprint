package app.gymprint.settings.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Geräteeinstellungen in der Synchronisation (#71, FA-SET-EX-02, ADR 0044): „neuester gewinnt“ je Feld, die Liste
 * {@code entries} als Ganzes. Die ID ist aus Person, Übung und Gym abgeleitet ({@link ExerciseSettingIds}). Bis es
 * Gyms gibt (#80, #86) sind Gym und Gerät immer leer („ohne Gym“). Zurücksetzen heißt, die Liste zu leeren.
 */
@Component
public class EquipmentSettingSyncHandler extends EntitySyncHandler<UserEquipmentSetting> {

    public static final String ENTITY = "equipment-setting";

    static final Set<String> FIELDS = Set.of("exerciseId", "gymId", "gymEquipmentId", "entries", "changedAt");

    private final UserEquipmentSettingRepository settings;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;

    public EquipmentSettingSyncHandler(
        UserEquipmentSettingRepository settings,
        ExerciseService exercises,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        JsonMapper json
    ) {
        super(changes, clock, properties);
        this.settings = settings;
        this.exercises = exercises;
        this.changes = changes;
        this.json = json;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.DELETE) {
            throw SyncErrors.operationNotAllowed();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        if (patch.get("gymId") != null || patch.get("gymEquipmentId") != null) {
            // Gym und Gerät ordnet erst das Training zu (#86); der Fremdschlüssel auf gym besteht seit #80
            throw SettingValues.invalid();
        }
        if (operation.op() == SyncOperationType.CREATE && find(ownerId, operation.id()).isEmpty()) {
            if (patch.get("exerciseId") == null) {
                throw SettingValues.invalid();
            }
            UUID exercise = SettingValues.uuid(patch.get("exerciseId"));
            if (!ExerciseSettingIds.equipmentSetting(ownerId, exercise, null).equals(operation.id())) {
                throw new NotFoundException();
            }
            if (!exercises.referenceable(ownerId, exercise).map(exercise::equals).orElse(false)) {
                throw SettingErrors.exerciseUnavailable();
            }
        }
        Optional<UserEquipmentSetting> existing = find(ownerId, operation.id());
        return super.apply(ownerId, existing.isPresent() ? SettingValues.withoutExerciseId(operation, existing.get().getExerciseId()) : operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<UserEquipmentSetting> find(UUID ownerId, UUID id) {
        return settings.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return settings.existsById(id);
    }

    @Override
    protected UserEquipmentSetting newEntity(UUID ownerId, UUID id) {
        return new UserEquipmentSetting(id, ownerId);
    }

    @Override
    protected void set(UserEquipmentSetting entity, String field, Object value) {
        switch (field) {
            case "exerciseId" -> {
                UUID exercise = SettingValues.uuid(value);
                if (entity.getExerciseId() != null && !entity.getExerciseId().equals(exercise)) {
                    throw SettingValues.invalid();
                }
                entity.changeExerciseId(exercise);
            }
            // Bis #86 nur leer erlaubt (geprüft in apply)
            case "gymId", "gymEquipmentId" -> {
                if (value != null) {
                    throw SettingValues.invalid();
                }
            }
            case "entries" -> entity.changeEntries(SettingValues.entries(json, value));
            case "changedAt" -> entity.changeChangedAt(SettingValues.instant(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(UserEquipmentSetting entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("exerciseId", entity.getExerciseId());
        fields.put("gymId", entity.getGymId());
        fields.put("gymEquipmentId", entity.getGymEquipmentId());
        fields.put("entries", SettingValues.readEntries(json, entity.getEntries()));
        fields.put("changedAt", entity.getChangedAt() == null ? null : entity.getChangedAt().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(UserEquipmentSetting entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(UserEquipmentSetting entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected UserEquipmentSetting save(UserEquipmentSetting entity) {
        if (entity.getExerciseId() == null) {
            throw SettingValues.invalid();
        }
        return settings.saveAndFlush(entity);
    }

    @Override
    protected void delete(UserEquipmentSetting entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<UserEquipmentSetting> action) {
        settings.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    /** Legt einen Datensatz außerhalb der Warteschlange an (Import, Zusammenführen) und meldet ihn. */
    UserEquipmentSetting create(UUID ownerId, UUID exerciseId, Map<String, Object> fields, FieldClocks clocks) {
        UserEquipmentSetting entity = new UserEquipmentSetting(ExerciseSettingIds.equipmentSetting(ownerId, exerciseId, null), ownerId);
        entity.changeExerciseId(exerciseId);
        fields.forEach((field, value) -> {
            if (("entries".equals(field) || "changedAt".equals(field)) && value != null) {
                set(entity, field, value);
            }
        });
        entity.changeFieldClock(clocks.format());
        UserEquipmentSetting saved = settings.saveAndFlush(entity);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    /** Entfernt einen Datensatz außerhalb der Warteschlange (Löschen der Übung, Zusammenführen). */
    void remove(UserEquipmentSetting entity) {
        settings.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
        changes.record(entity.getOwnerId(), ENTITY, entity.getId(), SyncChangeKind.DELETED, entity.getVersion() + 1);
    }

    Map<String, Object> fieldsOfSetting(UserEquipmentSetting entity) {
        return fieldsOf(entity);
    }
}
