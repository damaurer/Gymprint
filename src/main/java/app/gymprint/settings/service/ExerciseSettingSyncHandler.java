package app.gymprint.settings.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.settings.domain.SettingSource;
import app.gymprint.settings.domain.UserExerciseSetting;
import app.gymprint.settings.repository.UserExerciseSettingRepository;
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
 * Übungseinstellungen in der Synchronisation (#71, ADR 0044): „neuester gewinnt“ je Feld. Die ID muss die aus Person
 * und Übung abgeleitete sein ({@link ExerciseSettingIds}); sonst 404 wie bei einer fremden ID. Die Übung muss für die
 * Person verwendbar sein und ändert sich danach nicht mehr (beim Zusammenführen legt {@link ExerciseSettingUsage} den
 * Datensatz unter der neuen ID an). Löschen ist nicht vorgesehen: Zurücksetzen heißt, die Felder zu leeren.
 */
@Component
public class ExerciseSettingSyncHandler extends EntitySyncHandler<UserExerciseSetting> {

    public static final String ENTITY = "exercise-setting";

    static final Set<String> FIELDS = Set.of("exerciseId", "trackingType", "params", "setCount", "restSeconds", "source", "changedAt");

    private final UserExerciseSettingRepository settings;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;

    public ExerciseSettingSyncHandler(
        UserExerciseSettingRepository settings,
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
        Object exerciseId = operation.patchOrEmpty().get("exerciseId");
        if (operation.op() == SyncOperationType.CREATE && find(ownerId, operation.id()).isEmpty()) {
            if (exerciseId == null) {
                throw SettingValues.invalid();
            }
            UUID exercise = SettingValues.uuid(exerciseId);
            if (!ExerciseSettingIds.exerciseSetting(ownerId, exercise).equals(operation.id())) {
                throw new NotFoundException();
            }
            if (!exercises.referenceable(ownerId, exercise).map(exercise::equals).orElse(false)) {
                throw SettingErrors.exerciseUnavailable();
            }
        }
        Optional<UserExerciseSetting> existing = find(ownerId, operation.id());
        return super.apply(ownerId, existing.isPresent() ? SettingValues.withoutExerciseId(operation, existing.get().getExerciseId()) : operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<UserExerciseSetting> find(UUID ownerId, UUID id) {
        return settings.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return settings.existsById(id);
    }

    @Override
    protected UserExerciseSetting newEntity(UUID ownerId, UUID id) {
        return new UserExerciseSetting(id, ownerId);
    }

    @Override
    protected void set(UserExerciseSetting entity, String field, Object value) {
        switch (field) {
            case "exerciseId" -> {
                UUID exercise = SettingValues.uuid(value);
                if (entity.getExerciseId() != null && !entity.getExerciseId().equals(exercise)) {
                    // Die Übung eines Datensatzes steht mit seiner ID fest
                    throw SettingValues.invalid();
                }
                entity.changeExerciseId(exercise);
            }
            case "trackingType" -> entity.changeTrackingType(SettingValues.wire(TrackingType.class, value));
            case "params" -> entity.changeParams(SettingValues.params(json, value));
            case "setCount" -> entity.changeSetCount(SettingValues.integer(value, 1, 30));
            case "restSeconds" -> entity.changeRestSeconds(SettingValues.integer(value, 0, 3600));
            case "source" -> entity.changeSource(SettingValues.wire(SettingSource.class, value));
            case "changedAt" -> entity.changeChangedAt(SettingValues.instant(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(UserExerciseSetting entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("exerciseId", entity.getExerciseId());
        fields.put("trackingType", SettingValues.wireOrNull(entity.getTrackingType()));
        fields.put("params", SettingValues.readParams(json, entity.getParams()));
        fields.put("setCount", entity.getSetCount());
        fields.put("restSeconds", entity.getRestSeconds());
        fields.put("source", SettingValues.wireOrNull(entity.getSource()));
        fields.put("changedAt", entity.getChangedAt() == null ? null : entity.getChangedAt().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(UserExerciseSetting entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(UserExerciseSetting entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected UserExerciseSetting save(UserExerciseSetting entity) {
        if (entity.getExerciseId() == null) {
            throw SettingValues.invalid();
        }
        return settings.saveAndFlush(entity);
    }

    @Override
    protected void delete(UserExerciseSetting entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<UserExerciseSetting> action) {
        settings.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    /** Legt einen Datensatz außerhalb der Warteschlange an (Import, Zusammenführen) und meldet ihn der Änderungsfolge. */
    UserExerciseSetting create(UUID ownerId, UUID exerciseId, Map<String, Object> fields, FieldClocks clocks) {
        UserExerciseSetting entity = new UserExerciseSetting(ExerciseSettingIds.exerciseSetting(ownerId, exerciseId), ownerId);
        entity.changeExerciseId(exerciseId);
        fields.forEach((field, value) -> {
            if (!"exerciseId".equals(field) && value != null) {
                set(entity, field, value);
            }
        });
        entity.changeFieldClock(clocks.format());
        UserExerciseSetting saved = settings.saveAndFlush(entity);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    /** Entfernt einen Datensatz außerhalb der Warteschlange (Löschen der Übung, Zusammenführen). */
    void remove(UserExerciseSetting entity) {
        settings.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
        changes.record(entity.getOwnerId(), ENTITY, entity.getId(), SyncChangeKind.DELETED, entity.getVersion() + 1);
    }

    Map<String, Object> fieldsOfSetting(UserExerciseSetting entity) {
        return fieldsOf(entity);
    }
}
