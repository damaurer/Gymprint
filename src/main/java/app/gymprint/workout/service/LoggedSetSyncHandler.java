package app.gymprint.workout.service;

import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.LoggedSetRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.time.Clock;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Korrekturen je Satz einer abgeschlossenen Einheit (#64, docs/02 §3.6): „neuester gewinnt“ je Feld des Satzes.
 * {@code CREATE} fügt einer Übung der Einheit einen Satz hinzu ({@code sessionExerciseId}), {@code UPDATE} korrigiert,
 * {@code DELETE} entfernt ihn. Danach rechnet {@link WorkoutSessionSyncHandler} die Kennzahlen der Einheit neu.
 *
 * <p>Sätze kommen in der Erstbefüllung mit ihrer Einheit, nicht einzeln; in der Änderungsfolge stehen beide.
 */
@Component
public class LoggedSetSyncHandler extends EntitySyncHandler<LoggedSet> {

    public static final String ENTITY = "logged-set";

    private static final String SESSION_EXERCISE_ID = "sessionExerciseId";

    private static final Set<String> FIELDS;

    static {
        Set<String> fields = new HashSet<>(WorkoutCodec.SET_FIELDS);
        fields.add(SESSION_EXERCISE_ID);
        FIELDS = Set.copyOf(fields);
    }

    private final LoggedSetRepository sets;
    private final WorkoutSessionRepository sessions;
    private final WorkoutCodec codec;
    private final WorkoutSessionSyncHandler sessionHandler;

    public LoggedSetSyncHandler(
        LoggedSetRepository sets,
        WorkoutSessionRepository sessions,
        WorkoutCodec codec,
        WorkoutSessionSyncHandler sessionHandler,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.sets = sets;
        this.sessions = sessions;
        this.codec = codec;
        this.sessionHandler = sessionHandler;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    /**
     * {@code sessionExerciseId} zuerst: Es legt die Position hinten fest, eine mitgeschickte {@code position} gilt
     * danach, gleich in welcher Reihenfolge das Gerät die Felder sendet.
     */
    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.CREATE || !operation.patchOrEmpty().containsKey(SESSION_EXERCISE_ID)) {
            return super.apply(ownerId, operation);
        }
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put(SESSION_EXERCISE_ID, operation.patch().get(SESSION_EXERCISE_ID));
        patch.putAll(operation.patch());
        return super.apply(
            ownerId,
            new SyncOperation(
                operation.idempotencyKey(),
                operation.entity(),
                operation.id(),
                operation.baseVersion(),
                operation.op(),
                patch,
                operation.fieldClock(),
                operation.clientTs()
            )
        );
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<LoggedSet> find(UUID ownerId, UUID id) {
        return sets.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return sets.existsById(id);
    }

    @Override
    protected LoggedSet newEntity(UUID ownerId, UUID id) {
        return new LoggedSet(id, ownerId);
    }

    @Override
    protected void set(LoggedSet set, String field, Object value) {
        if (SESSION_EXERCISE_ID.equals(field)) {
            UUID exerciseId = WorkoutCodec.uuid(value, true);
            if (!set.isNew()) {
                if (!exerciseId.equals(set.getExercise().getId())) {
                    throw SyncErrors.operationNotAllowed();
                }
                return;
            }
            // Fremde und unbekannte Übungen sehen gleich aus
            WorkoutSession session = sessions.findByExercise(exerciseId, set.getOwnerId()).orElseThrow(NotFoundException::new);
            SessionExercise exercise = session.exercise(exerciseId).orElseThrow(NotFoundException::new);
            if (exercise.getSets().size() >= SessionExercise.MAX_SETS) {
                throw WorkoutErrors.invalid();
            }
            // Hinten anhängen: nach dem Satz mit der größten Position, auch wenn davor einer gelöscht wurde
            set.changePosition(exercise.getSets().stream().mapToInt(LoggedSet::getPosition).max().orElse(-1) + 1);
            exercise.addSet(set);
            return;
        }
        codec.setField(set, field, value);
    }

    @Override
    protected Map<String, Object> fieldsOf(LoggedSet set) {
        Map<String, Object> fields = new LinkedHashMap<>(WorkoutCodec.setToWire(set));
        fields.remove("id");
        return fields;
    }

    @Override
    protected FieldClocks clocks(LoggedSet set) {
        return FieldClocks.parse(set.getFieldClock());
    }

    @Override
    protected void setClocks(LoggedSet set, FieldClocks clocks) {
        set.changeFieldClock(clocks.format());
    }

    @Override
    protected LoggedSet save(LoggedSet set) {
        if (set.getExercise() == null) {
            throw WorkoutErrors.invalid();
        }
        WorkoutCodec.checkSet(set);
        LoggedSet saved = sets.saveAndFlush(set);
        sessionHandler.corrected(saved.getExercise().getSession());
        return saved;
    }

    @Override
    protected void delete(LoggedSet set) {
        SessionExercise exercise = set.getExercise();
        exercise.removeSet(set);
        sessionHandler.corrected(exercise.getSession());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<LoggedSet> action) {
        // Sätze stehen in der Erstbefüllung bei ihrer Einheit
    }
}
