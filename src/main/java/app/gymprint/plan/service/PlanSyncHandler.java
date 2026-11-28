package app.gymprint.plan.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.plan.domain.PlanExercise;
import app.gymprint.plan.domain.PlanOrigin;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.PlanStore;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

/**
 * Pläne in der Synchronisation (#58, ADR 0033): ganzes Aggregat mit Versionsprüfung ({@link ConflictRule#VERSION_CHECK}).
 *
 * <ul>
 *   <li>{@code baseVersion} gleich: Die Felder des Patches werden übernommen.
 *   <li>{@code baseVersion} älter: Drei-Wege-Vergleich gegen die gespeicherte Fassung dieser Version
 *       ({@link PlanMerge}). Getrennte Änderungen werden zusammengeführt, Überschneidungen ergeben einen Konflikt mit
 *       dem Serverstand; der Client zeigt beide Fassungen (FA-PWA-05). Ist die Fassung nicht mehr aufbewahrt, ist es
 *       ebenfalls ein Konflikt.
 *   <li>{@code exercises} kommt im Patch immer als vollständige Liste. Neue oder geänderte Übungs-IDs müssen für die
 *       Person verwendbar sein ({@link ExerciseService#referenceable}); eine zusammengeführte Übung wird durch ihr Ziel
 *       ersetzt.
 *   <li>Herkunft: Das Gerät legt Pläne nur als {@code own} oder {@code imported} an; danach ändert sie sich nicht.
 * </ul>
 *
 * Jede gespeicherte Version wird als Fassung aufbewahrt ({@link #KEEP_REVISIONS} je Plan). Die geschätzte Dauer
 * berechnet {@link PlanDuration} beim Speichern.
 */
@Component
public class PlanSyncHandler extends EntitySyncHandler<WorkoutPlan> {

    public static final String ENTITY = "plan";

    /** So viele Versionen je Plan bleiben als Basis für die Zusammenführung erhalten. */
    public static final int KEEP_REVISIONS = 50;

    private static final Set<String> FIELDS = Set.copyOf(PlanCodec.FIELDS);
    private static final Set<PlanOrigin> DEVICE_ORIGINS = Set.of(PlanOrigin.OWN, PlanOrigin.IMPORTED);

    private final WorkoutPlanRepository plans;
    private final PlanStore store;
    private final PlanCodec codec;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final SharedPlanSyncHandler shares;
    private final org.springframework.context.ApplicationEventPublisher publisher;

    public PlanSyncHandler(
        WorkoutPlanRepository plans,
        PlanStore store,
        PlanCodec codec,
        ExerciseService exercises,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        SharedPlanSyncHandler shares,
        org.springframework.context.ApplicationEventPublisher publisher
    ) {
        super(changes, clock, properties);
        this.plans = plans;
        this.store = store;
        this.codec = codec;
        this.exercises = exercises;
        this.changes = changes;
        this.clock = clock;
        this.shares = shares;
        this.publisher = publisher;
    }

    /** Meldet geänderte Übungen eines bestehenden Plans als {@link PlanEdited} (Protokoll im Programm, #106). */
    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        List<PlanEdited.Item> before = operation.op() == app.gymprint.sync.service.SyncOperationType.UPDATE
            ? find(ownerId, operation.id()).map(PlanSyncHandler::items).orElse(null)
            : null;
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (before != null && outcome.status() == app.gymprint.sync.service.SyncStatus.APPLIED) {
            find(ownerId, operation.id()).map(PlanSyncHandler::items).filter(after -> !after.equals(before)).ifPresent(after ->
                publisher.publishEvent(new PlanEdited(ownerId, operation.id(), before, after))
            );
        }
        return outcome;
    }

    private static List<PlanEdited.Item> items(WorkoutPlan plan) {
        return plan.getExercises().stream().map(exercise -> new PlanEdited.Item(exercise.getExerciseId(), exercise.getSets().size())).toList();
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.VERSION_CHECK;
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<WorkoutPlan> find(UUID ownerId, UUID id) {
        return plans.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return plans.existsById(id);
    }

    @Override
    protected WorkoutPlan newEntity(UUID ownerId, UUID id) {
        return new WorkoutPlan(id, ownerId);
    }

    @Override
    protected void set(WorkoutPlan plan, String field, Object value) {
        Object canonical = codec.parse(field, value);
        if ("origin".equals(field)) {
            PlanOrigin origin = WireValue.parse(PlanOrigin.class, (String) canonical);
            if (origin == plan.getOrigin()) {
                return;
            }
            if (!plan.isNew() || !DEVICE_ORIGINS.contains(origin)) {
                throw PlanErrors.invalid();
            }
        }
        apply(plan, field, canonical);
    }

    /** Übernimmt einen kanonischen Wert; neue oder geänderte Übungs-IDs werden vorher geprüft und aufgelöst. */
    void apply(WorkoutPlan plan, String field, Object canonical) {
        Object value = "exercises".equals(field) ? checkedExercises(plan, PlanCodec.exerciseList(canonical)) : canonical;
        codec.apply(plan, field, value);
    }

    private List<PlanExerciseData> checkedExercises(WorkoutPlan plan, List<PlanExerciseData> incoming) {
        Map<UUID, UUID> current = plan
            .getExercises()
            .stream()
            .collect(Collectors.toMap(PlanExercise::getId, PlanExercise::getExerciseId));
        Map<UUID, UUID> resolved = new LinkedHashMap<>();
        List<PlanExerciseData> checked = new ArrayList<>();
        for (PlanExerciseData exercise : incoming) {
            if (!current.containsKey(exercise.id()) && store.planExerciseIdTaken(exercise.id(), plan.getId())) {
                throw PlanErrors.invalid();
            }
            if (exercise.exerciseId().equals(current.get(exercise.id()))) {
                checked.add(exercise);
                continue;
            }
            UUID target = resolved.computeIfAbsent(exercise.exerciseId(), id ->
                exercises.referenceable(plan.getOwnerId(), id).orElseThrow(PlanErrors::exerciseUnavailable)
            );
            checked.add(exercise.withExerciseId(target));
        }
        return checked;
    }

    @Override
    protected Map<String, Object> fieldsOf(WorkoutPlan plan) {
        Map<String, Object> fields = codec.toWire(codec.state(plan));
        fields.put("estimatedDurationSeconds", plan.getEstimatedDurationSeconds());
        return fields;
    }

    @Override
    protected WorkoutPlan save(WorkoutPlan plan) {
        if (plan.getName() == null) {
            throw PlanErrors.invalid();
        }
        Map<String, Object> state = codec.state(plan);
        String json = codec.toJson(state);
        plan.changeEstimatedDurationSeconds(PlanDuration.estimate(PlanCodec.exerciseList(state.get("exercises")), PlanDuration.SECONDS_PER_SET));
        plan.changeContentHash(PlanCodec.hash(json));
        WorkoutPlan saved = plans.saveAndFlush(plan);
        store.storeRevision(saved.getId(), saved.getVersion(), json, clock.instant());
        store.pruneRevisions(saved.getId(), saved.getVersion(), KEEP_REVISIONS);
        return saved;
    }

    /**
     * Speichert eine Änderung, die nicht aus der Warteschlange kommt (Zusammenführen von Übungen, Import), und meldet
     * sie an die Änderungsfolge, falls sich die Version geändert hat.
     */
    WorkoutPlan persist(WorkoutPlan plan, SyncChangeKind kind) {
        long before = plan.isNew() ? -1 : plan.getVersion();
        WorkoutPlan saved = save(plan);
        if (saved.getVersion() != before) {
            changes.record(saved.getOwnerId(), ENTITY, saved.getId(), kind, saved.getVersion());
        }
        return saved;
    }

    @Override
    protected void delete(WorkoutPlan plan) {
        // Links auf den Plan verschwinden mit ihm (#62, Fremdschlüssel); die Geräte erfahren es über die Folge
        shares.planDeleted(plan.getOwnerId(), plan.getId());
        plans.deleteByIdAndOwnerId(plan.getId(), plan.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<WorkoutPlan> action) {
        plans.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    @Override
    protected Optional<SyncOutcome> mergeOnConflict(WorkoutPlan current, SyncOperation operation) {
        if (operation.baseVersion() == null) {
            return Optional.empty();
        }
        Optional<String> base = store.findRevision(current.getId(), operation.baseVersion());
        if (base.isEmpty()) {
            return Optional.empty();
        }
        Map<String, Object> patch = codec.parsePatch(operation.patchOrEmpty());
        if (patch.containsKey("origin") && !Objects.equals(patch.get("origin"), current.getOrigin().wire())) {
            throw PlanErrors.invalid();
        }
        Map<String, Object> server = codec.state(current);
        Optional<Map<String, Object>> merged = PlanMerge.merge(codec.parseState(base.get()), server, patch);
        if (merged.isEmpty()) {
            return Optional.empty();
        }
        for (String field : PlanCodec.FIELDS) {
            if (!Objects.equals(merged.get().get(field), server.get(field))) {
                apply(current, field, merged.get().get(field));
            }
        }
        WorkoutPlan saved = persist(current, SyncChangeKind.UPDATED);
        return Optional.of(SyncOutcome.applied(saved.getVersion(), stateOf(saved), List.of()));
    }

    /** Stand wie in der Antwort der Vorlage: ID, Version und Felder. */
    private Map<String, Object> stateOf(WorkoutPlan plan) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", plan.getId());
        state.put("version", plan.getVersion());
        state.putAll(fieldsOf(plan));
        return state;
    }
}
