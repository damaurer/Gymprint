package app.gymprint.workout.service;

import app.gymprint.event.DomainEvents;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.gym.service.GymReferences;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.workout.domain.ActiveWorkout;
import app.gymprint.workout.domain.GymSource;
import app.gymprint.workout.event.RecordDetail;
import app.gymprint.workout.event.WorkoutRecordsChanged;
import app.gymprint.workout.event.WorkoutStarted;
import app.gymprint.workout.repository.ActiveWorkoutRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Aktives Training in der Synchronisation (#64, docs/02 §3.6): Zwischenstand über die Warteschlange, „neuester
 * gewinnt“ je Feld. Der Server ist am Erfassen eines Satzes nicht beteiligt; er prüft nur Aufbau und Übungsverweise.
 *
 * <ul>
 *   <li>FR-01: Je Person höchstens ein aktives Training. Ein neues neben einem laufenden ergibt
 *       {@code error.workout.alreadyActive}; der Client fragt dann, ob das laufende fortgesetzt oder verworfen wird.
 *   <li>Erstes Anlegen meldet {@link WorkoutStarted} (FR-34); ein Anlegen nach verlorener Quittung oder ein
 *       Fortsetzen auf einem anderen Gerät nicht.
 *   <li>Ändern sich dadurch die neuen Bestleistungen im Stand ({@link LiveRecords}), meldet jedes Speichern
 *       {@link WorkoutRecordsChanged} mit der vollständigen Liste (#118); Verwerfen meldet eine leere.
 *   <li>Abbrechen ist {@code DELETE} und hinterlässt keine Einheit (FR-02); den Abschluss erledigt
 *       {@link WorkoutSessionSyncHandler} über {@code activeWorkoutId}.
 *   <li>Ein Plan, den die Person nicht (mehr) hat, wird als {@code null} gespeichert; der Planname bleibt.
 *   <li>Gym (#86): Ein nicht lesbares oder unbekanntes Gym (z. B. offline angelegt und noch nicht übertragen) wird
 *       {@code null}, ein zusammengeführtes zeigt auf sein Ziel; das Training scheitert daran nie.
 * </ul>
 */
@Component
public class ActiveWorkoutSyncHandler extends EntitySyncHandler<ActiveWorkout> {

    public static final String ENTITY = "active-workout";

    static final Set<String> FIELDS = Set.of("startedAt", "planId", "planName", "state", "expandedExerciseId", "deviceId", "gymId", "withoutGym", "gymSource", "programDayId", "plannedFor");

    private final ActiveWorkoutRepository workouts;
    private final WorkoutCodec codec;
    private final ExerciseService exercises;
    private final PlanReferences plans;
    private final GymReferences gyms;
    private final WeeklyPlanSource program;
    private final DomainEvents events;
    private final SyncChangeRecorder changes;
    private final LiveRecords liveRecords;

    public ActiveWorkoutSyncHandler(
        ActiveWorkoutRepository workouts,
        WorkoutCodec codec,
        ExerciseService exercises,
        PlanReferences plans,
        GymReferences gyms,
        // Das Programm liest Einheiten über ProgramSessions; ohne @Lazy entstünde ein Kreis
        @org.springframework.context.annotation.Lazy WeeklyPlanSource program,
        DomainEvents events,
        SyncChangeRecorder changes,
        LiveRecords liveRecords,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.workouts = workouts;
        this.codec = codec;
        this.exercises = exercises;
        this.plans = plans;
        this.gyms = gyms;
        this.program = program;
        this.events = events;
        this.changes = changes;
        this.liveRecords = liveRecords;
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
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<ActiveWorkout> find(UUID ownerId, UUID id) {
        return workouts.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return workouts.existsById(id);
    }

    @Override
    protected ActiveWorkout newEntity(UUID ownerId, UUID id) {
        if (workouts.findByOwnerId(ownerId).isPresent()) {
            throw WorkoutErrors.alreadyActive();
        }
        return new ActiveWorkout(id, ownerId);
    }

    @Override
    protected void set(ActiveWorkout workout, String field, Object value) {
        switch (field) {
            case "startedAt" -> workout.changeStartedAt(WorkoutCodec.required(codec.instant(value)));
            case "planId" -> {
                UUID planId = WorkoutCodec.uuid(value, false);
                workout.changePlanId(plans.exists(workout.getOwnerId(), planId) ? planId : null);
            }
            case "planName" -> workout.changePlanName(WorkoutCodec.text(value, 100));
            case "state" -> workout.changeState(checkedState(workout.getOwnerId(), codec.state(value)));
            case "expandedExerciseId" -> workout.changeExpandedExerciseId(WorkoutCodec.uuid(value, false));
            case "deviceId" -> workout.changeDeviceId(WorkoutCodec.text(value, 100));
            // Ein Gym, das die Person nicht lesen darf oder (noch) nicht gibt, wird leer; ein zusammengeführtes zeigt auf sein Ziel
            case "gymId" -> workout.changeGymId(gyms.target(workout.getOwnerId(), WorkoutCodec.uuid(value, false)).orElse(null));
            case "withoutGym" -> workout.changeWithoutGym(value != null && WorkoutCodec.bool(value));
            case "gymSource" -> workout.changeGymSource(value == null ? null : WorkoutCodec.wire(GymSource.class, value));
            // Trainingstag des Programms (#106): fremd, unbekannt oder gelöscht wird leer
            case "programDayId" -> {
                UUID dayId = WorkoutCodec.uuid(value, false);
                workout.changeProgramDayId(dayId != null && program.ownsDay(workout.getOwnerId(), dayId) ? dayId : null);
            }
            case "plannedFor" -> workout.changePlannedFor(WorkoutCodec.date(value));
            default -> throw WorkoutErrors.invalid();
        }
    }

    /**
     * Jüngerer Stand (#72): Sätze, die nur der gespeicherte kennt, bleiben ({@link ActiveWorkoutStateMerge}); so gehen
     * Sätze eines anderen Geräts nicht verloren, die dieses Gerät beim Schreiben noch nicht kannte.
     */
    @Override
    protected void setNewer(ActiveWorkout workout, String field, Object value) {
        if (!"state".equals(field)) {
            set(workout, field, value);
            return;
        }
        Map<String, Object> incoming = codec.readState(codec.state(value));
        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(codec.readState(workout.getState()), incoming);
        workout.changeState(checkedState(workout.getOwnerId(), codec.state(merged)));
    }

    /**
     * Älterer Stand (#72): verworfen bis auf Sätze und Übungen, die der gespeicherte nicht kennt und die keiner der
     * beiden zurückgenommen hat; der Zeitpunkt des gespeicherten Stands bleibt.
     */
    @Override
    protected boolean mergeOlder(ActiveWorkout workout, String field, Object value) {
        if (!"state".equals(field)) {
            return false;
        }
        Map<String, Object> stored = codec.readState(workout.getState());
        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(codec.readState(codec.state(value)), stored);
        if (merged == stored) {
            return false;
        }
        workout.changeState(checkedState(workout.getOwnerId(), codec.state(merged)));
        return true;
    }

    /** Übungsverweise im Stand müssen für die Person verwendbar sein; zusammengeführte zeigen auf ihr Ziel. */
    @SuppressWarnings("unchecked")
    private String checkedState(UUID ownerId, String stateJson) {
        Map<String, Object> state = codec.readState(stateJson);
        if (!(state.get("exercises") instanceof List<?> list)) {
            return stateJson;
        }
        Map<UUID, UUID> resolved = new LinkedHashMap<>();
        boolean changed = false;
        List<Object> checked = new ArrayList<>();
        for (Object item : list) {
            Map<String, Object> exercise = new LinkedHashMap<>((Map<String, Object>) item);
            if (exercise.get("exerciseId") != null) {
                UUID id = WorkoutCodec.uuid(exercise.get("exerciseId"), true);
                UUID target = resolved.computeIfAbsent(id, original ->
                    exercises.referenceable(ownerId, original).orElseThrow(WorkoutErrors::exerciseUnavailable)
                );
                if (!target.equals(id)) {
                    exercise.put("exerciseId", target.toString());
                    changed = true;
                }
            }
            checked.add(exercise);
        }
        if (!changed) {
            return stateJson;
        }
        state.put("exercises", checked);
        return codec.writeState(state);
    }

    @Override
    protected Map<String, Object> fieldsOf(ActiveWorkout workout) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("startedAt", workout.getStartedAt());
        fields.put("planId", workout.getPlanId());
        fields.put("planName", workout.getPlanName());
        fields.put("state", codec.readState(workout.getState()));
        fields.put("expandedExerciseId", workout.getExpandedExerciseId());
        fields.put("deviceId", workout.getDeviceId());
        fields.put("gymId", workout.getGymId());
        fields.put("withoutGym", workout.isWithoutGym());
        fields.put("gymSource", WorkoutCodec.wireOrNull(workout.getGymSource()));
        fields.put("programDayId", workout.getProgramDayId());
        fields.put("plannedFor", workout.getPlannedFor() == null ? null : workout.getPlannedFor().toString());
        // Letzte Aktualisierung auf einem Gerät: jüngster Zeitpunkt eines übernommenen Felds
        fields.put("lastUpdatedAt", FieldClocks.parse(workout.getFieldClock()).asMap().values().stream().max(Instant::compareTo).orElse(null));
        return fields;
    }

    @Override
    protected FieldClocks clocks(ActiveWorkout workout) {
        return FieldClocks.parse(workout.getFieldClock());
    }

    @Override
    protected void setClocks(ActiveWorkout workout, FieldClocks clocks) {
        workout.changeFieldClock(clocks.format());
    }

    @Override
    protected ActiveWorkout save(ActiveWorkout workout) {
        if (workout.getStartedAt() == null) {
            throw WorkoutErrors.invalid();
        }
        boolean started = workout.isNew();
        List<RecordDetail> records = liveRecords.of(workout);
        String digest = LiveRecords.digest(records);
        boolean recordsChanged = !Objects.equals(digest, workout.getRecordDigest());
        workout.changeRecordDigest(digest);
        ActiveWorkout saved = workouts.saveAndFlush(workout);
        if (started) {
            events.publish(
                new WorkoutStarted(saved.getOwnerId(), saved.getId(), saved.getPlanId(), saved.getPlanName(), exerciseCount(saved), saved.getStartedAt())
            );
        }
        if (recordsChanged) {
            // Neue oder zurückgenommene Bestleistung im laufenden Training (#118): Kontrahenten sammeln und melden sie
            events.publish(new WorkoutRecordsChanged(saved.getOwnerId(), saved.getId(), records));
        }
        return saved;
    }

    private int exerciseCount(ActiveWorkout workout) {
        return codec.readState(workout.getState()).get("exercises") instanceof List<?> list ? list.size() : 0;
    }

    @Override
    protected void delete(ActiveWorkout workout) {
        if (workout.getRecordDigest() != null) {
            // Verworfen (FR-02): noch nicht gemeldete Bestleistungen entfallen
            events.publish(new WorkoutRecordsChanged(workout.getOwnerId(), workout.getId(), List.of()));
        }
        workouts.deleteByIdAndOwnerId(workout.getId(), workout.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ActiveWorkout> action) {
        workouts.findByOwnerId(ownerId).ifPresent(action);
    }

    /** Abschluss (FR-02): Das aktive Training endet mit der Einheit; die Geräte erfahren es über die Folge. */
    void completed(UUID ownerId, UUID activeWorkoutId) {
        workouts
            .findByIdAndOwnerId(activeWorkoutId, ownerId)
            .ifPresent(workout -> {
                long version = workout.getVersion();
                workouts.deleteByIdAndOwnerId(workout.getId(), ownerId);
                changes.record(ownerId, ENTITY, workout.getId(), SyncChangeKind.DELETED, version + 1);
            });
    }

    /** Für das Zusammenführen von Übungen: ersetzt Verweise im Stand und meldet die Änderung. */
    @SuppressWarnings("unchecked")
    boolean reassign(UUID ownerId, UUID id, UUID from, UUID to) {
        Optional<ActiveWorkout> found = workouts.findByIdAndOwnerId(id, ownerId);
        if (found.isEmpty()) {
            return false;
        }
        ActiveWorkout workout = found.get();
        Map<String, Object> state = codec.readState(workout.getState());
        if (!(state.get("exercises") instanceof List<?> list)) {
            return false;
        }
        boolean changed = false;
        List<Object> updated = new ArrayList<>();
        for (Object item : list) {
            Map<String, Object> exercise = new LinkedHashMap<>((Map<String, Object>) item);
            if (Objects.equals(String.valueOf(exercise.get("exerciseId")), from.toString())) {
                exercise.put("exerciseId", to.toString());
                changed = true;
            }
            // Nur heute ersetzt (#72): Auch die Übung aus dem Plan zeigt auf das Ziel, sonst landet in der Einheit der alte Verweis
            if (
                exercise.get("replacedFrom") instanceof Map<?, ?> origin &&
                Objects.equals(String.valueOf(origin.get("exerciseId")), from.toString())
            ) {
                Map<String, Object> replaced = new LinkedHashMap<>((Map<String, Object>) origin);
                replaced.put("exerciseId", to.toString());
                exercise.put("replacedFrom", replaced);
                changed = true;
            }
            updated.add(exercise);
        }
        if (!changed) {
            return false;
        }
        state.put("exercises", updated);
        workout.changeState(codec.writeState(state));
        ActiveWorkout saved = workouts.saveAndFlush(workout);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return true;
    }
}
