package app.gymprint.settings.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.gym.service.GymReferences;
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
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Geräteeinstellungen in der Synchronisation (#71, FA-SET-EX-02, ADR 0044): „neuester gewinnt“ je Feld, die Liste
 * {@code entries} als Ganzes. Die ID ist aus Person, Übung und Gym abgeleitet ({@link ExerciseSettingIds}). Seit #86
 * gibt es Einträge je Gym (E-34): Das Gym steht beim Anlegen fest, muss für die Person lesbar sein (sonst 404) und
 * bleibt danach unverändert; leer heißt „ohne Gym“. Das Gerät im Gym (zuletzt genutzt, #87) muss zu diesem Gym gehören. Zurücksetzen heißt, die Liste zu
 * leeren.
 */
@Component
public class EquipmentSettingSyncHandler extends EntitySyncHandler<UserEquipmentSetting> {

    public static final String ENTITY = "equipment-setting";

    static final Set<String> FIELDS = Set.of("exerciseId", "gymId", "gymEquipmentId", "entries", "changedAt");

    private final UserEquipmentSettingRepository settings;
    private final ExerciseService exercises;
    private final GymReferences gyms;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;

    public EquipmentSettingSyncHandler(
        UserEquipmentSettingRepository settings,
        ExerciseService exercises,
        GymReferences gyms,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        JsonMapper json
    ) {
        super(changes, clock, properties);
        this.settings = settings;
        this.exercises = exercises;
        this.gyms = gyms;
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
        Optional<UserEquipmentSetting> stored = find(ownerId, operation.id());
        if (patch.get("gymEquipmentId") != null) {
            // Zuletzt genutztes Gerät (#87): nur ein Gerät des Gyms dieser Einstellung, das die Person lesen darf
            UUID gym = stored.isPresent() ? stored.get().getGymId() : patch.get("gymId") == null ? null : SettingValues.uuid(patch.get("gymId"));
            if (gym == null || !gyms.equipmentIn(ownerId, gym, SettingValues.uuid(patch.get("gymEquipmentId")))) {
                throw SettingValues.invalid();
            }
        }
        if (stored.isPresent() && patch.containsKey("gymId") && !Objects.equals(stored.get().getGymId(), patch.get("gymId") == null ? null : SettingValues.uuid(patch.get("gymId")))) {
            // Das Gym ist Teil der ID und bleibt nach dem Anlegen fest
            throw SettingValues.invalid();
        }
        if (operation.op() == SyncOperationType.CREATE && stored.isEmpty()) {
            if (patch.get("exerciseId") == null) {
                throw SettingValues.invalid();
            }
            UUID exercise = SettingValues.uuid(patch.get("exerciseId"));
            UUID gym = patch.get("gymId") == null ? null : SettingValues.uuid(patch.get("gymId"));
            if (!ExerciseSettingIds.equipmentSetting(ownerId, exercise, gym).equals(operation.id())) {
                throw new NotFoundException();
            }
            if (gym != null && !gyms.readable(ownerId, gym)) {
                throw new NotFoundException();
            }
            if (!exercises.referenceable(ownerId, exercise).map(exercise::equals).orElse(false)) {
                throw SettingErrors.exerciseUnavailable();
            }
        }
        return super.apply(ownerId, stored.isPresent() ? SettingValues.withoutExerciseId(operation, stored.get().getExerciseId()) : operation);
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
            // Gym: nur beim Anlegen, geprüft in apply (lesbar, Teil der ID)
            case "gymId" -> entity.changeGymId(value == null ? null : SettingValues.uuid(value));
            // Geprüft in apply (Gerät des Gyms)
            case "gymEquipmentId" -> entity.changeGymEquipmentId(value == null ? null : SettingValues.uuid(value));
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
        return create(ownerId, exerciseId, null, fields, clocks);
    }

    /** Wie {@link #create(UUID, UUID, Map, FieldClocks)}, für ein Gym (#86); das Gym prüft der Aufrufer ({@link #gymReadable}). */
    UserEquipmentSetting create(UUID ownerId, UUID exerciseId, UUID gymId, Map<String, Object> fields, FieldClocks clocks) {
        UserEquipmentSetting entity = new UserEquipmentSetting(ExerciseSettingIds.equipmentSetting(ownerId, exerciseId, gymId), ownerId);
        entity.changeExerciseId(exerciseId);
        entity.changeGymId(gymId);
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

    /** Verknüpft das zuletzt genutzte Gerät außerhalb der Warteschlange (#90, Zusammenführen) und meldet es. */
    void linkEquipment(UserEquipmentSetting entity, UUID gymEquipmentId) {
        entity.changeGymEquipmentId(gymEquipmentId);
        UserEquipmentSetting saved = settings.saveAndFlush(entity);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
    }

    /** Darf die Person das Gym lesen (Import von Einstellungen je Gym)? */
    boolean gymReadable(UUID ownerId, UUID gymId) {
        return gyms.readable(ownerId, gymId);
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
