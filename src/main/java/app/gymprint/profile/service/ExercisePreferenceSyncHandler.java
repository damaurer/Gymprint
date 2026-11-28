package app.gymprint.profile.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.profile.domain.ExercisePreference;
import app.gymprint.profile.domain.PreferenceKind;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.repository.ExercisePreferenceRepository;
import app.gymprint.sync.service.ConflictRule;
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
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Übungsvorlieben in der Synchronisation (#105, FA-FIT-08): ID aus Person und Übung ({@link ProfileIds}, sonst 404),
 * die Übung steht mit der ID fest und muss für die Person verwendbar sein. „Neuester gewinnt“ für die Art; Löschen
 * entfernt die Vorliebe.
 */
@Component
public class ExercisePreferenceSyncHandler extends ProfileEntitySyncHandler<ExercisePreference> {

    public static final String ENTITY = "exercise-preference";

    static final Set<String> FIELDS = Set.of("exerciseId", "kind");

    private final ExercisePreferenceRepository preferences;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;

    ExercisePreferenceSyncHandler(
        ExercisePreferenceRepository preferences,
        ExerciseService exercises,
        ProvenanceService provenance,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties, provenance, events);
        this.preferences = preferences;
        this.exercises = exercises;
        this.changes = changes;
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
        if (operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        if (operation.op() == SyncOperationType.CREATE && find(ownerId, operation.id()).isEmpty()) {
            UUID exercise = ProfileValues.uuid(operation.patchOrEmpty().get("exerciseId"));
            if (!ProfileIds.exercisePreference(ownerId, exercise).equals(operation.id())) {
                throw new NotFoundException();
            }
            if (!exercises.referenceable(ownerId, exercise).map(exercise::equals).orElse(false)) {
                throw ProfileErrors.exerciseUnavailable();
            }
        }
        boolean excludedBefore = find(ownerId, operation.id()).map(p -> EXCLUDED.equals(p.getKind())).orElse(false);
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (outcome.status() == app.gymprint.sync.service.SyncStatus.APPLIED) {
            boolean excludedAfter = operation.op() != SyncOperationType.DELETE && find(ownerId, operation.id()).map(p -> EXCLUDED.equals(p.getKind())).orElse(false);
            // ausgeschlossene Übungen sind wesentlich für das Programm (#109, FA-PROG-08)
            if (excludedBefore != excludedAfter) {
                profileChanged(ownerId);
            }
        }
        return outcome;
    }

    private static final String EXCLUDED = "excluded";

    @Override
    protected Set<ProfileSection> sections(Collection<String> fields) {
        return Set.of(ProfileSection.PREFERENCES);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<ExercisePreference> find(UUID ownerId, UUID id) {
        return preferences.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return preferences.existsById(id);
    }

    @Override
    protected ExercisePreference newEntity(UUID ownerId, UUID id) {
        return new ExercisePreference(id, ownerId);
    }

    @Override
    protected void set(ExercisePreference entity, String field, Object value) {
        switch (field) {
            case "exerciseId" -> {
                UUID exercise = ProfileValues.uuid(value);
                if (entity.getExerciseId() != null && !entity.getExerciseId().equals(exercise)) {
                    throw ProfileValues.invalid();
                }
                entity.changeExerciseId(exercise);
            }
            case "kind" -> entity.changeKind(ProfileValues.wire(PreferenceKind.class, value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(ExercisePreference entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("exerciseId", entity.getExerciseId());
        fields.put("kind", entity.getKind());
        return fields;
    }

    @Override
    protected FieldClocks clocks(ExercisePreference entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(ExercisePreference entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected ExercisePreference save(ExercisePreference entity) {
        if (entity.getExerciseId() == null || entity.getKind() == null) {
            throw ProfileValues.invalid();
        }
        return preferences.saveAndFlush(entity);
    }

    @Override
    protected void delete(ExercisePreference entity) {
        preferences.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ExercisePreference> action) {
        preferences.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(action);
    }

    /** Legt eine Vorliebe außerhalb der Warteschlange an (Import, Zusammenführen). */
    ExercisePreference create(UUID ownerId, UUID exerciseId, String kind) {
        ExercisePreference preference = new ExercisePreference(ProfileIds.exercisePreference(ownerId, exerciseId), ownerId);
        preference.changeExerciseId(exerciseId);
        preference.changeKind(kind);
        ExercisePreference saved = preferences.saveAndFlush(preference);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    /** Entfernt eine Vorliebe außerhalb der Warteschlange (Löschen der Übung, Zusammenführen). */
    void remove(ExercisePreference preference) {
        preferences.deleteByIdAndOwnerId(preference.getId(), preference.getOwnerId());
        changes.record(preference.getOwnerId(), ENTITY, preference.getId(), SyncChangeKind.DELETED, preference.getVersion() + 1);
    }
}
