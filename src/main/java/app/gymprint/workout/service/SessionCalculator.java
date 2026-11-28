package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.SessionTotals;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.event.RecordDetail;
import app.gymprint.workout.repository.WorkoutStore;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Kennzahlen und neue Bestleistungen einer Einheit auf dem Server (#67) nach den gemeinsamen Regeln von
 * {@link WorkoutMetrics}. Frühere Bestwerte kommen aus den Sätzen der Person in Einheiten, die vor dieser begonnen
 * haben ({@link WorkoutStore#setsOf}).
 */
@Component
public class SessionCalculator {

    /** Ausführungszeit eines Satzes ohne Zeitangaben (FR-28). */
    public static final int SECONDS_PER_SET = WorkoutMetrics.SECONDS_PER_SET;

    private final WorkoutStore store;
    private final JsonMapper json;

    SessionCalculator(WorkoutStore store, JsonMapper json) {
        this.store = store;
        this.json = json;
    }

    /**
     * Berechnet Kennzahlen und neue Bestleistungen und setzt beides an der Einheit. Liefert die Bestleistungen als
     * Ereignisse; ob sie gemeldet werden, entscheidet der Aufrufer (nur beim Abschluss).
     */
    public List<PersonalRecordAchieved> calculate(WorkoutSession session) {
        List<WorkoutMetrics.Exercise> exercises = metricsOf(session, json);
        List<WorkoutStore.SetRow> rows = store.setsOf(session.getOwnerId(), exerciseIds(session), session.getId(), session.getStartedAt());
        Map<String, WorkoutMetrics.Bests> previous = WorkoutMetrics.bests(exercisesOf(rows));
        List<WorkoutMetrics.Record> records = WorkoutMetrics.records(exercises, previous);
        Map<String, UUID> sessionExerciseOfSet = new LinkedHashMap<>();
        Map<String, String> names = new LinkedHashMap<>();
        for (SessionExercise exercise : session.getExercises()) {
            names.putIfAbsent(exercise.getExerciseId().toString(), exercise.getExerciseName());
            for (LoggedSet set : exercise.getSets()) {
                sessionExerciseOfSet.put(set.getId().toString(), exercise.getId());
            }
        }
        List<RecordDetail> details = RecordFacts.details(exercises, rows, previous, records, names);
        UUID workoutId = session.getCompletesActiveWorkoutId().orElse(session.getId());
        List<Map<String, Object>> stored = new ArrayList<>();
        List<PersonalRecordAchieved> events = new ArrayList<>();
        for (int i = 0; i < records.size(); i++) {
            WorkoutMetrics.Record record = records.get(i);
            RecordDetail detail = details.get(i);
            UUID exerciseId = UUID.fromString(record.key());
            UUID setId = UUID.fromString(record.setId());
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("exerciseId", exerciseId);
            item.put("sessionExerciseId", sessionExerciseOfSet.get(record.setId()));
            item.put("setId", setId);
            item.put("kind", record.kind().wire());
            item.put("reps", record.reps());
            item.put("value", record.value());
            item.put("unit", record.kind().unit());
            stored.add(item);
            events.add(
                new PersonalRecordAchieved(
                    session.getOwnerId(),
                    session.getId(),
                    setId,
                    exerciseId,
                    record.kind().wire(),
                    record.reps(),
                    record.value(),
                    record.kind().unit(),
                    workoutId,
                    detail.exerciseName(),
                    detail.previousValue(),
                    detail.priorSessions(),
                    // Ohne Zeitpunkt des Satzes zählt das Ende der Einheit, nie der Eingang (24 Stunden, FA-RIVAL-21)
                    detail.achievedAt() != null ? detail.achievedAt() : session.getEndedAt()
                )
            );
        }
        session.changePersonalRecords(json.writeValueAsString(stored));
        session.changeTotals(totals(session, records.size()));
        return events;
    }

    /** Kennzahlen aus Zeiten, Zielsätzen und Sätzen mit der gegebenen Zahl neuer Bestleistungen. */
    SessionTotals totals(WorkoutSession session, int personalRecordCount) {
        WorkoutMetrics.Totals totals = WorkoutMetrics.totals(session.getStartedAt(), session.getEndedAt(), metricsOf(session, json));
        return new SessionTotals(
            totals.durationSeconds(),
            totals.activeSeconds(),
            totals.pauseSeconds(),
            totals.setCount(),
            totals.volumeKg(),
            totals.workSeconds(),
            totals.distanceMeters(),
            totals.planFulfillmentPercent(),
            personalRecordCount
        );
    }

    /** Übungs-IDs der Einheit, z. B. für die Bestwerte nach einer Änderung. */
    static Set<UUID> exerciseIds(WorkoutSession session) {
        Set<UUID> ids = new LinkedHashSet<>();
        session.getExercises().forEach(exercise -> ids.add(exercise.getExerciseId()));
        return ids;
    }

    /** Sätze aus der Datenbank je Übung und Erfassungsart, in ihrer Reihenfolge. */
    static List<WorkoutMetrics.Exercise> exercisesOf(List<WorkoutStore.SetRow> rows) {
        Map<String, List<WorkoutMetrics.Set>> sets = new LinkedHashMap<>();
        Map<String, WorkoutStore.SetRow> first = new LinkedHashMap<>();
        for (WorkoutStore.SetRow row : rows) {
            String key = row.exerciseId() + "/" + row.trackingType();
            first.putIfAbsent(key, row);
            sets
                .computeIfAbsent(key, k -> new ArrayList<>())
                .add(
                    new WorkoutMetrics.Set(
                        row.setId().toString(),
                        WireValue.parse(SetType.class, row.setType()),
                        row.weightKg(),
                        row.reps(),
                        row.durationSeconds(),
                        row.distanceMeters(),
                        row.rounds(),
                        null,
                        null,
                        null
                    )
                );
        }
        List<WorkoutMetrics.Exercise> result = new ArrayList<>();
        for (Map.Entry<String, List<WorkoutMetrics.Set>> entry : sets.entrySet()) {
            WorkoutStore.SetRow row = first.get(entry.getKey());
            result.add(new WorkoutMetrics.Exercise(row.exerciseId().toString(), WireValue.parse(TrackingType.class, row.trackingType()), null, List.of(), entry.getValue()));
        }
        result.addAll(amrapExercisesOf(rows));
        return result;
    }

    /**
     * Übungen früherer AMRAP-Gruppen je Einheit für „meiste Runden“ (#70); die Gruppe trägt die Einheit vorangestellt,
     * damit Einheiten desselben Plans getrennt bleiben. Die Sätze zählen für die übrigen Bestwerte schon oben mit
     * (doppelt schadet nicht, Bestwerte sind Höchstwerte).
     */
    static List<WorkoutMetrics.Exercise> amrapExercisesOf(List<WorkoutStore.SetRow> rows) {
        Map<String, List<WorkoutMetrics.Set>> sets = new LinkedHashMap<>();
        Map<String, WorkoutStore.SetRow> first = new LinkedHashMap<>();
        for (WorkoutStore.SetRow row : rows) {
            if (row.groupId() == null || !"amrap".equals(row.groupType())) {
                continue;
            }
            String key = row.sessionId() + "/" + row.groupId() + "/" + row.exerciseId() + "/" + row.trackingType();
            first.putIfAbsent(key, row);
            sets
                .computeIfAbsent(key, k -> new ArrayList<>())
                .add(
                    new WorkoutMetrics.Set(
                        row.setId().toString(),
                        WireValue.parse(SetType.class, row.setType()),
                        row.weightKg(),
                        row.reps(),
                        row.durationSeconds(),
                        row.distanceMeters(),
                        row.rounds(),
                        null,
                        null,
                        null,
                        row.round(),
                        row.partial()
                    )
                );
        }
        List<WorkoutMetrics.Exercise> result = new ArrayList<>();
        for (Map.Entry<String, List<WorkoutMetrics.Set>> entry : sets.entrySet()) {
            WorkoutStore.SetRow row = first.get(entry.getKey());
            WorkoutMetrics.Group group = new WorkoutMetrics.Group(
                row.sessionId() + "/" + row.groupId(),
                row.groupType(),
                groupParam(row.groupParams(), "timeCapSeconds"),
                groupParam(row.groupParams(), "minutes")
            );
            result.add(
                new WorkoutMetrics.Exercise(row.exerciseId().toString(), WireValue.parse(TrackingType.class, row.trackingType()), null, List.of(), entry.getValue(), group)
            );
        }
        return result;
    }

    private static final JsonMapper PARAMS_JSON = JsonMapper.builder().build();

    /** Ganzzahliger Parameter der Gruppe; {@code null} ohne. */
    static Integer groupParam(String groupParams, String key) {
        if (groupParams == null) {
            return null;
        }
        Object value = WorkoutCodec.jsonList(PARAMS_JSON, "[" + groupParams + "]").getFirst().get(key);
        return value instanceof Number number ? number.intValue() : null;
    }

    /** Übungen der Einheit für die Rechenregeln; Übersprungen und Ersetzt folgen mit #72. */
    static List<WorkoutMetrics.Exercise> metricsOf(WorkoutSession session, JsonMapper json) {
        List<WorkoutMetrics.Exercise> result = new ArrayList<>();
        for (SessionExercise exercise : session.getExercises()) {
            List<WorkoutMetrics.Target> targets = WorkoutCodec
                .jsonList(json, exercise.getTargets())
                .stream()
                .map(target ->
                    new WorkoutMetrics.Target(integer(target.get("reps")), integer(target.get("durationSeconds")), decimal(target.get("distanceMeters")), integer(target.get("rounds")))
                )
                .toList();
            List<WorkoutMetrics.Set> sets = exercise
                .getSets()
                .stream()
                .map(set ->
                    new WorkoutMetrics.Set(
                        set.getId().toString(),
                        set.getSetType(),
                        set.getWeightKg(),
                        set.getReps(),
                        set.getDurationSeconds(),
                        set.getDistanceMeters(),
                        set.getRounds(),
                        set.getStartedAt(),
                        set.getCompletedAt(),
                        set.getSide(),
                        set.getRound(),
                        set.isPartial()
                    )
                )
                .toList();
            WorkoutMetrics.Group group = exercise.getGroupId() == null
                ? null
                : new WorkoutMetrics.Group(
                    exercise.getGroupId().toString(),
                    exercise.getGroupType() == null ? null : exercise.getGroupType().wire(),
                    groupParam(exercise.getGroupParams(), "timeCapSeconds"),
                    groupParam(exercise.getGroupParams(), "minutes")
                );
            result.add(
                new WorkoutMetrics.Exercise(
                    exercise.getExerciseId().toString(),
                    exercise.getTrackingType(),
                    exercise.getStatus() == null ? null : exercise.getStatus().wire(),
                    targets,
                    sets,
                    group
                )
            );
        }
        return result;
    }

    private static Integer integer(Object value) {
        return value instanceof Number number ? number.intValue() : null;
    }

    private static BigDecimal decimal(Object value) {
        return value instanceof Number number ? new BigDecimal(number.toString()) : null;
    }
}
