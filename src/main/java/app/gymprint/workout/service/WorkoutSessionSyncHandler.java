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
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.workout.domain.GymSource;
import app.gymprint.workout.domain.InputMethod;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.event.SessionCompleted;
import app.gymprint.workout.event.SessionCorrected;
import app.gymprint.workout.event.SessionDeleted;
import app.gymprint.workout.repository.LoggedSetRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutStore;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Abgeschlossene Einheiten in der Synchronisation (#64, docs/02 §3.6).
 *
 * <ul>
 *   <li>Abschluss: {@code CREATE} mit allen Übungen und Sätzen. Es gibt keinen Konflikt beim Anlegen (FR-02); ein
 *       wiederholtes Anlegen nach verlorener Quittung ändert nichts. Mit {@code activeWorkoutId} endet das aktive
 *       Training in derselben Transaktion. Ein zweites Anlegen nach verlorener Quittung liefert den Serverstand. Danach
 *       berechnet der Server Kennzahlen und Bestleistungen ({@link SessionCalculator}, {@link PersonalRecordService}),
 *       vergleicht mit den Kennzahlen des Geräts ({@code clientMetrics}) und meldet {@link SessionCompleted} sowie je
 *       neuer Bestleistung {@link PersonalRecordAchieved}.
 *   <li>Korrekturen: Ende, Bewertung, Notiz und Gym über {@code UPDATE} nach „neuester gewinnt“ je Feld; einzelne
 *       Sätze über {@link LoggedSetSyncHandler}. Übungen, Start und Plan bleiben, wie sie angelegt wurden. Jede
 *       Korrektur berechnet neu und meldet {@link SessionCorrected}.
 *   <li>Löschen meldet {@link SessionDeleted}.
 *   <li>Abschluss, Korrektur und Löschen schreiben in derselben Transaktion die Wochenwerte fort
 *       ({@link WeeklyStatsService}, #77).
 *   <li>Ein Plan, den die Person nicht (mehr) hat, wird als {@code null} gespeichert; der Planname bleibt
 *       (FA-PLAN-07). Wird der Plan später gelöscht, leert der Fremdschlüssel den Verweis.
 * </ul>
 */
@Component
public class WorkoutSessionSyncHandler extends EntitySyncHandler<WorkoutSession> {

    public static final String ENTITY = "workout-session";

    static final Set<String> FIELDS = Set.of(
        "activeWorkoutId",
        "planId",
        "planName",
        "startedAt",
        "endedAt",
        "endCorrected",
        "rating",
        "note",
        "programDayId",
        "plannedFor",
        "gymId",
        "gymSource",
        "exercises",
        "clientMetrics"
    );

    /** Nur beim Anlegen; danach ist die Einheit in diesen Teilen unveränderlich. */
    static final Set<String> CREATE_ONLY = Set.of("activeWorkoutId", "planId", "planName", "startedAt", "programDayId", "plannedFor", "exercises", "clientMetrics");

    /** Kennzahlen, die das Gerät beim Abschluss selbst berechnet hat; nur für den Vergleich (#67). */
    static final List<String> COMPARED_METRICS = List.of(
        "durationSeconds",
        "activeSeconds",
        "pauseSeconds",
        "setCount",
        "volumeKg",
        "workSeconds",
        "distanceMeters",
        "planFulfillmentPercent"
    );

    private final WorkoutSessionRepository sessions;
    private final LoggedSetRepository sets;
    private final WorkoutStore store;
    private final WorkoutCodec codec;
    private final SessionCalculator calculator;
    private final PersonalRecordService personalRecords;
    private final WeeklyStatsService weeklyStats;
    private final MeterRegistry meters;
    private final ExerciseService exercises;
    private final PlanReferences plans;
    private final GymReferences gyms;
    private final WeeklyPlanSource program;
    private final ActiveWorkoutSyncHandler activeWorkouts;
    private final DomainEvents events;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    public WorkoutSessionSyncHandler(
        WorkoutSessionRepository sessions,
        LoggedSetRepository sets,
        WorkoutStore store,
        WorkoutCodec codec,
        SessionCalculator calculator,
        PersonalRecordService personalRecords,
        WeeklyStatsService weeklyStats,
        MeterRegistry meters,
        ExerciseService exercises,
        PlanReferences plans,
        GymReferences gyms,
        // Das Programm liest Einheiten über ProgramSessions; ohne @Lazy entstünde ein Kreis
        @org.springframework.context.annotation.Lazy WeeklyPlanSource program,
        ActiveWorkoutSyncHandler activeWorkouts,
        DomainEvents events,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.sessions = sessions;
        this.sets = sets;
        this.store = store;
        this.codec = codec;
        this.calculator = calculator;
        this.personalRecords = personalRecords;
        this.weeklyStats = weeklyStats;
        this.meters = meters;
        this.exercises = exercises;
        this.plans = plans;
        this.gyms = gyms;
        this.program = program;
        this.activeWorkouts = activeWorkouts;
        this.events = events;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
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
     * Ein zweites Anlegen derselben Einheit (verlorene Quittung, neue Operation) ändert nichts: Die Einheit wird nur
     * angehängt (FR-02); Korrekturen kommen als {@code UPDATE}.
     */
    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.CREATE) {
            Optional<WorkoutSession> existing = find(ownerId, operation.id());
            if (existing.isPresent()) {
                return SyncOutcome.applied(existing.get().getVersion(), read(ownerId, operation.id()).orElseThrow(), List.of());
            }
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<WorkoutSession> find(UUID ownerId, UUID id) {
        return sessions.findByIdAndOwnerId(id, ownerId);
    }

    /**
     * Eine Seite der Änderungsfolge mit vielen Einheiten (Nachholen nach langer Pause, zweites Gerät, Import) in zwei
     * Abfragen statt einer je Einheit, Übung und Satzliste (#257).
     */
    @Override
    protected List<WorkoutSession> findAll(UUID ownerId, Collection<UUID> ids) {
        List<WorkoutSession> found = sessions.findAllWithExercises(ownerId, ids);
        if (!found.isEmpty()) {
            sessions.fetchSetsOf(ownerId, ids);
        }
        return found;
    }

    @Override
    protected boolean idTaken(UUID id) {
        return sessions.existsById(id);
    }

    @Override
    protected WorkoutSession newEntity(UUID ownerId, UUID id) {
        return new WorkoutSession(id, ownerId);
    }

    @Override
    protected void set(WorkoutSession session, String field, Object value) {
        if (!session.isNew() && CREATE_ONLY.contains(field)) {
            throw SyncErrors.operationNotAllowed();
        }
        switch (field) {
            case "activeWorkoutId" -> session.completesActiveWorkout(WorkoutCodec.uuid(value, false));
            case "planId" -> {
                UUID planId = WorkoutCodec.uuid(value, false);
                session.changePlanId(plans.exists(session.getOwnerId(), planId) ? planId : null);
            }
            case "planName" -> session.changePlanName(WorkoutCodec.text(value, 100));
            case "startedAt" -> session.changeStartedAt(WorkoutCodec.required(codec.instant(value)));
            case "endedAt" -> session.changeEndedAt(WorkoutCodec.required(codec.instant(value)));
            case "endCorrected" -> session.changeEndCorrected(value != null && WorkoutCodec.bool(value));
            case "rating" -> session.changeRating(WorkoutCodec.integer(value, 1, 5));
            case "note" -> session.changeNote(WorkoutCodec.text(value, WorkoutSession.MAX_NOTE));
            // Wie der Plan: ein fremder, unbekannter oder gelöschter Programmtag wird leer (#106)
            case "programDayId" -> {
                UUID dayId = WorkoutCodec.uuid(value, false);
                session.changeProgramDayId(dayId != null && program.ownsDay(session.getOwnerId(), dayId) ? dayId : null);
            }
            case "plannedFor" -> session.changePlannedFor(WorkoutCodec.date(value));
            // Wie beim aktiven Training: nicht lesbar oder unbekannt wird leer, zusammengeführt zeigt auf das Ziel (#86)
            case "gymId" -> session.changeGymId(gyms.target(session.getOwnerId(), WorkoutCodec.uuid(value, false)).orElse(null));
            case "gymSource" -> session.changeGymSource(value == null ? null : WorkoutCodec.wire(GymSource.class, value));
            case "exercises" -> session.replaceExercises(exercisesOf(session.getOwnerId(), value));
            case "clientMetrics" -> session.reportClientMetrics(value instanceof Map<?, ?> map ? map : null);
            default -> throw WorkoutErrors.invalid();
        }
    }

    /** Übungen mit Sätzen; Übungs-IDs müssen für die Person verwendbar sein, vergebene UUIDs sind ungültig. */
    List<SessionExercise> exercisesOf(UUID ownerId, Object value) {
        Map<UUID, UUID> resolved = new LinkedHashMap<>();
        Set<UUID> setIds = new HashSet<>();
        List<SessionExercise> result = new ArrayList<>();
        for (WorkoutCodec.ExerciseInput input : codec.exercises(value, WorkoutSession.MAX_EXERCISES)) {
            SessionExercise exercise = input.exercise();
            if (store.sessionExerciseIdTaken(exercise.getId())) {
                throw WorkoutErrors.invalid();
            }
            exercise.changeExerciseId(
                resolved.computeIfAbsent(exercise.getExerciseId(), id -> exercises.referenceable(ownerId, id).orElseThrow(WorkoutErrors::exerciseUnavailable))
            );
            int position = 0;
            for (Map<?, ?> setMap : input.sets()) {
                LoggedSet set = codec.newSet(ownerId, setMap, position++);
                if (!setIds.add(set.getId()) || sets.existsById(set.getId())) {
                    throw WorkoutErrors.invalid();
                }
                exercise.addSet(set);
            }
            result.add(exercise);
        }
        return result;
    }

    @Override
    protected Map<String, Object> fieldsOf(WorkoutSession session) {
        // Herkunft nur lesend: das Gerät gibt sie im Export ohne Verbindung wieder (ADR 0067)
        Map<String, Object> fields = stateOf(session, json);
        fields.put("origin", session.getOrigin().wire());
        return fields;
    }

    /** Felder wie im Sync-Protokoll, mit Kennzahlen, Übungen und Sätzen; auch für den Export. */
    static Map<String, Object> stateOf(WorkoutSession session, JsonMapper json) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("planId", session.getPlanId());
        fields.put("planName", session.getPlanName());
        fields.put("startedAt", session.getStartedAt());
        fields.put("endedAt", session.getEndedAt());
        fields.put("endCorrected", session.isEndCorrected());
        fields.put("rating", session.getRating());
        fields.put("note", session.getNote());
        fields.put("programDayId", session.getProgramDayId());
        fields.put("plannedFor", session.getPlannedFor() == null ? null : session.getPlannedFor().toString());
        fields.put("gymId", session.getGymId());
        fields.put("gymSource", WorkoutCodec.wireOrNull(session.getGymSource()));
        var totals = session.getTotals();
        fields.put("durationSeconds", totals.durationSeconds());
        fields.put("activeSeconds", totals.activeSeconds());
        fields.put("pauseSeconds", totals.pauseSeconds());
        fields.put("setCount", totals.setCount());
        fields.put("volumeKg", totals.volumeKg());
        fields.put("workSeconds", totals.workSeconds());
        fields.put("distanceMeters", totals.distanceMeters());
        fields.put("planFulfillmentPercent", totals.planFulfillmentPercent());
        fields.put("personalRecordCount", totals.personalRecordCount());
        fields.put("personalRecords", WorkoutCodec.jsonList(json, session.getPersonalRecords()));
        fields.put("revisedAt", session.getRevisedAt());
        fields.put("exercises", session.getExercises().stream().map(exercise -> WorkoutCodec.exerciseToWire(exercise, json)).toList());
        return fields;
    }

    @Override
    protected FieldClocks clocks(WorkoutSession session) {
        return FieldClocks.parse(session.getFieldClock());
    }

    @Override
    protected void setClocks(WorkoutSession session, FieldClocks clocks) {
        session.changeFieldClock(clocks.format());
        Instant created = clocks.get("exercises");
        if (session.isNew() && created != null) {
            // Sätze beginnen mit dem Zeitpunkt des Abschlusses; spätere Korrekturen je Satz sind jünger
            for (SessionExercise exercise : session.getExercises()) {
                for (LoggedSet set : exercise.getSets()) {
                    FieldClocks setClocks = FieldClocks.empty();
                    for (String field : WorkoutCodec.SET_FIELDS) {
                        setClocks = setClocks.with(field, created);
                    }
                    set.changeFieldClock(setClocks.format());
                }
            }
        }
    }

    /** Start und Ende sind Pflicht, das Ende liegt nicht vor dem Start. */
    static void checkTimes(WorkoutSession session) {
        if (session.getStartedAt() == null || session.getEndedAt() == null || session.getEndedAt().isBefore(session.getStartedAt())) {
            throw WorkoutErrors.invalid();
        }
    }

    @Override
    protected WorkoutSession save(WorkoutSession session) {
        checkTimes(session);
        boolean completed = session.isNew();
        List<PersonalRecordAchieved> records = calculator.calculate(session);
        if (!completed) {
            session.revise(clock.instant());
        }
        WorkoutSession saved = sessions.saveAndFlush(session);
        personalRecords.refresh(saved.getOwnerId(), SessionCalculator.exerciseIds(saved));
        weeklyStats.refresh(session);
        recalculateLater(saved);
        if (completed) {
            compareClientMetrics(session);
            countInputs(session);
            saved.getCompletesActiveWorkoutId().ifPresent(id -> activeWorkouts.completed(saved.getOwnerId(), id));
            events.publish(new SessionCompleted(saved.getOwnerId(), saved.getId(), saved.getPlanId(), saved.getStartedAt(), saved.getEndedAt()));
            records.forEach(events::publish);
        } else {
            events.publish(new SessionCorrected(saved.getOwnerId(), saved.getId()));
        }
        return saved;
    }

    /**
     * Der Server ist maßgeblich; weichen die Kennzahlen des Geräts ab, zählt das die Metrik
     * {@code gymprint.workout.metrics} mit {@code result=mismatch} (sollte nie vorkommen, docs/02 §3.7.15). Nur Zahlen,
     * nie Inhalte.
     */
    private void compareClientMetrics(WorkoutSession session) {
        Map<?, ?> client = session.getClientMetrics();
        if (client == null) {
            return;
        }
        var totals = session.getTotals();
        Map<String, Object> server = new LinkedHashMap<>();
        server.put("durationSeconds", totals.durationSeconds());
        server.put("activeSeconds", totals.activeSeconds());
        server.put("pauseSeconds", totals.pauseSeconds());
        server.put("setCount", totals.setCount());
        server.put("volumeKg", totals.volumeKg());
        server.put("workSeconds", totals.workSeconds());
        server.put("distanceMeters", totals.distanceMeters());
        server.put("planFulfillmentPercent", totals.planFulfillmentPercent());
        boolean match = COMPARED_METRICS.stream().allMatch(key -> sameNumber(client.get(key), server.get(key)));
        Counter.builder("gymprint.workout.metrics").tag("result", match ? "match" : "mismatch").register(meters).increment();
    }

    /** Höchstwert je Zähler und Einheit; mehr kann ein Training nicht haben (Schutz gegen unsinnige Werte). */
    static final int MAX_VOICE_COUNT = 10_000;

    /**
     * Kennzahlen der Sprachbefehle ohne Personenbezug (#74, docs/02 §4.3a Qualitätssicherung): Sätze je Eingabeweg
     * ({@code gymprint.workout.sets}) und die Zähler des Geräts ({@code gymprint.voice.commands} mit {@code result} =
     * {@code executed}, {@code undone}, {@code not_understood}, {@code basic_only}). Nur Zahlen ohne Person, gespeichert wird nichts.
     */
    private void countInputs(WorkoutSession session) {
        Map<InputMethod, Long> inputs = new EnumMap<>(InputMethod.class);
        for (var exercise : session.getExercises()) {
            for (var set : exercise.getSets()) {
                inputs.merge(set.getInputMethod(), 1L, Long::sum);
            }
        }
        inputs.forEach((input, count) ->
            Counter.builder("gymprint.workout.sets").tag("input", input.wire()).register(meters).increment(count));
        Map<?, ?> client = session.getClientMetrics();
        if (client == null) {
            return;
        }
        countVoice(client.get("voiceCommands"), "executed");
        countVoice(client.get("voiceUndone"), "undone");
        countVoice(client.get("voiceNotUnderstood"), "not_understood");
        // Mit den Grundbefehlen ausgewertet: offline, Trainer aus oder Modell zu langsam (#113)
        countVoice(client.get("voiceBasicOnly"), "basic_only");
    }

    private void countVoice(Object value, String result) {
        if (value instanceof Number number && number.doubleValue() > 0) {
            double count = Math.min(Math.floor(number.doubleValue()), MAX_VOICE_COUNT);
            Counter.builder("gymprint.voice.commands").tag("result", result).register(meters).increment(count);
        }
    }

    private static boolean sameNumber(Object client, Object server) {
        if (client == null || server == null) {
            return client == null && server == null;
        }
        if (!(client instanceof Number number) || !Double.isFinite(number.doubleValue())) {
            return false;
        }
        return new BigDecimal(number.toString()).compareTo(new BigDecimal(server.toString())) == 0;
    }

    /**
     * Nach einer Korrektur eines Satzes (über {@link LoggedSetSyncHandler}): Kennzahlen und Bestleistungen neu, neue
     * Version der Einheit, Meldung an die Änderungsfolge und {@link SessionCorrected}.
     */
    void corrected(WorkoutSession session) {
        calculator.calculate(session);
        session.revise(clock.instant());
        WorkoutSession saved = sessions.saveAndFlush(session);
        personalRecords.refresh(saved.getOwnerId(), SessionCalculator.exerciseIds(saved));
        weeklyStats.refresh(session);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        recalculateLater(saved);
        events.publish(new SessionCorrected(saved.getOwnerId(), saved.getId()));
    }

    /**
     * Speichert eine Einheit, die nicht aus der Warteschlange kommt (Import, Zusammenführen von Übungen), ohne
     * Ereignis, und meldet sie an die Änderungsfolge. Die Bestwerte berechnet der Aufrufer danach einmal für die
     * Person neu ({@link WorkoutRecalculation}).
     */
    WorkoutSession persist(WorkoutSession session, SyncChangeKind kind) {
        checkTimes(session);
        if (kind == SyncChangeKind.UPDATED) {
            session.revise(clock.instant());
        }
        calculator.calculate(session);
        WorkoutSession saved = sessions.saveAndFlush(session);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), kind, saved.getVersion());
        return saved;
    }

    /**
     * Speichert eine neu berechnete Einheit ({@link WorkoutRecalculation}): neue Version und Meldung an die
     * Änderungsfolge, aber ohne Korrekturzeitpunkt, weil die Person nichts geändert hat (wie {@link #recalculateLater}).
     */
    WorkoutSession persistRecalculated(WorkoutSession session) {
        WorkoutSession saved = sessions.saveAndFlush(session);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return saved;
    }

    /**
     * Speichert eine importierte Einheit (#94): Herkunft {@code imported}, ohne Ereignis, nur mit den Kennzahlen aus
     * ihren eigenen Sätzen. Bestleistungen gegenüber früheren Einheiten setzt danach {@link WorkoutRecalculation} für
     * alle auf einmal, statt für jede Einheit den ganzen Verlauf zu lesen.
     */
    WorkoutSession persistImported(WorkoutSession session) {
        checkTimes(session);
        session.markImported();
        session.changeTotals(calculator.totals(session, 0));
        WorkoutSession saved = sessions.saveAndFlush(session);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    @Override
    protected void delete(WorkoutSession session) {
        var exerciseIds = SessionCalculator.exerciseIds(session);
        sessions.deleteByIdAndOwnerId(session.getId(), session.getOwnerId());
        personalRecords.refresh(session.getOwnerId(), exerciseIds);
        weeklyStats.refresh(session);
        recalculateLater(session);
        events.publish(new SessionDeleted(session.getOwnerId(), session.getId()));
    }

    /**
     * Neue Bestleistungen einer Einheit gelten gegenüber den Sätzen früher begonnener Einheiten. Kommt eine frühere
     * Einheit später an (zweites Gerät, Nachtrag, Sync in anderer Reihenfolge), wird eine korrigiert oder gelöscht,
     * stimmen die Momentaufnahmen späterer Einheiten mit denselben Übungen nicht mehr; sie werden hier neu berechnet,
     * mit neuer Version und Meldung an die Änderungsfolge, aber ohne Ereignis und ohne Korrekturzeitpunkt (wie
     * {@link WorkoutRecalculation}). Die Wochenwerte ihrer Wochen folgen.
     */
    void recalculateLater(WorkoutSession changed) {
        Set<UUID> exerciseIds = SessionCalculator.exerciseIds(changed);
        if (exerciseIds.isEmpty()) {
            return;
        }
        List<Instant> endedAts = new ArrayList<>();
        for (WorkoutSession later : sessions.findAllByOwnerIdAndStartedAtGreaterThanEqualOrderByStartedAtAscIdAsc(changed.getOwnerId(), changed.getStartedAt())) {
            if (later.getId().equals(changed.getId()) || Collections.disjoint(exerciseIds, SessionCalculator.exerciseIds(later))) {
                continue;
            }
            String records = later.getPersonalRecords();
            int count = later.getTotals().personalRecordCount();
            calculator.calculate(later);
            if (records.equals(later.getPersonalRecords()) && count == later.getTotals().personalRecordCount()) {
                continue;
            }
            WorkoutSession saved = sessions.saveAndFlush(later);
            changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            endedAts.add(saved.getEndedAt());
        }
        if (!endedAts.isEmpty()) {
            weeklyStats.refresh(changed.getOwnerId(), endedAts);
        }
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<WorkoutSession> action) {
        sessions.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId).forEach(action);
    }

    /**
     * Nur für {@code DevRestoreSimulation} (Profil {@code dev}): löscht Einheiten, die nach {@code since} endeten, ohne Meldung an die
     * Änderungsfolge, als hätte eine Wiederherstellung sie verloren.
     */
    public int forgetEndedAfter(UUID ownerId, Instant since) {
        List<WorkoutSession> recent = sessions
            .findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)
            .stream()
            .filter(session -> session.getEndedAt() != null && session.getEndedAt().isAfter(since))
            .toList();
        recent.forEach(this::delete);
        return recent.size();
    }
}
