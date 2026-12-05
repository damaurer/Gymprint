package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.workout.domain.ActiveWorkout;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.event.RecordDetail;
import app.gymprint.workout.repository.WorkoutStore;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Neue Bestleistungen des laufenden Trainings (#118, FA-RIVAL-09): dieselben Regeln wie beim Abschluss
 * ({@link WorkoutMetrics#records}) gegen die Sätze früherer Einheiten, aber aus dem Stand des aktiven Trainings, damit
 * Kontrahenten schon während des Trainings davon erfahren. Zurückgenommene Sätze stehen nicht mehr im Stand und fallen
 * damit heraus. Unlesbare Sätze zählen nicht; das Training scheitert daran nie.
 */
@Component
class LiveRecords {

    private final WorkoutStore store;
    private final WorkoutCodec codec;

    LiveRecords(WorkoutStore store, WorkoutCodec codec) {
        this.store = store;
        this.codec = codec;
    }

    /** Bestleistungen im aktuellen Stand, je Übung und Art die beste. */
    List<RecordDetail> of(ActiveWorkout workout) {
        if (workout.getStartedAt() == null) {
            return List.of();
        }
        Map<String, String> names = new LinkedHashMap<>();
        List<WorkoutMetrics.Exercise> exercises = exercisesOf(codec.readState(workout.getState()), names);
        Set<UUID> ids = new LinkedHashSet<>();
        exercises.forEach(exercise -> ids.add(UUID.fromString(exercise.key())));
        if (ids.isEmpty() || exercises.stream().allMatch(exercise -> exercise.sets().isEmpty())) {
            return List.of();
        }
        List<WorkoutStore.SetRow> rows = store.setsOf(workout.getOwnerId(), ids, null, workout.getStartedAt());
        Map<String, WorkoutMetrics.Bests> previous = WorkoutMetrics.bests(SessionCalculator.exercisesOf(rows));
        List<WorkoutMetrics.Record> records = WorkoutMetrics.records(exercises, previous);
        return RecordFacts.details(exercises, rows, previous, records, names);
    }

    /** Fingerabdruck der Liste: gleich, solange dieselben Sätze dieselben Bestleistungen setzen. */
    static String digest(List<RecordDetail> records) {
        if (records.isEmpty()) {
            return null;
        }
        StringBuilder text = new StringBuilder();
        for (RecordDetail record : records) {
            text.append(record.setId()).append('/').append(record.kind()).append('/').append(record.reps()).append('/').append(record.value().toPlainString()).append(';');
        }
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.toString().getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Übungen und erfasste Sätze aus dem Stand ({@code exercises[].loggedSets}) für die Rechenregeln. */
    static List<WorkoutMetrics.Exercise> exercisesOf(Map<String, Object> state, Map<String, String> names) {
        List<WorkoutMetrics.Exercise> result = new ArrayList<>();
        if (!(state.get(ActiveWorkoutStateMerge.EXERCISES) instanceof List<?> list)) {
            return result;
        }
        for (Object item : list) {
            if (!(item instanceof Map<?, ?> exercise)) {
                continue;
            }
            UUID exerciseId = uuid(exercise.get("exerciseId"));
            TrackingType type = wire(TrackingType.class, exercise.get("trackingType"));
            if (exerciseId == null || type == null) {
                continue;
            }
            if (exercise.get("exerciseName") instanceof String name) {
                names.putIfAbsent(exerciseId.toString(), name);
            }
            List<WorkoutMetrics.Set> sets = new ArrayList<>();
            if (exercise.get(ActiveWorkoutStateMerge.SETS) instanceof List<?> logged) {
                for (Object entry : logged) {
                    WorkoutMetrics.Set set = entry instanceof Map<?, ?> map ? set(map) : null;
                    if (set != null) {
                        sets.add(set);
                    }
                }
            }
            WorkoutMetrics.Group group = null;
            if (exercise.get("groupId") instanceof String groupId) {
                Map<?, ?> params = exercise.get("groupParams") instanceof Map<?, ?> map ? map : Map.of();
                group = new WorkoutMetrics.Group(
                    groupId,
                    exercise.get("groupType") instanceof String groupType ? groupType : null,
                    integer(params.get("timeCapSeconds")),
                    integer(params.get("minutes"))
                );
            }
            result.add(new WorkoutMetrics.Exercise(exerciseId.toString(), type, null, List.of(), sets, group));
        }
        return result;
    }

    private static WorkoutMetrics.Set set(Map<?, ?> map) {
        // Sätze tragen UUIDs vom Gerät; ein anderer Wert kann keine Bestleistung sein (Bezug für die Idempotenz)
        if (!(map.get("id") instanceof String id) || uuid(id) == null) {
            return null;
        }
        SetType setType = wire(SetType.class, map.get("setType"));
        return new WorkoutMetrics.Set(
            id,
            setType == null ? SetType.NORMAL : setType,
            decimal(map.get("weightKg")),
            integer(map.get("reps")),
            integer(map.get("durationSeconds")),
            decimal(map.get("distanceMeters")),
            integer(map.get("rounds")),
            instant(map.get("startedAt")),
            instant(map.get("completedAt")),
            wire(SetSide.class, map.get("side")),
            integer(map.get("round")),
            Boolean.TRUE.equals(map.get("partial"))
        );
    }

    private static <E extends Enum<E> & WireValue> E wire(Class<E> type, Object value) {
        if (!(value instanceof String text)) {
            return null;
        }
        try {
            return WireValue.parse(type, text);
        } catch (RuntimeException e) {
            return null;
        }
    }

    private static UUID uuid(Object value) {
        try {
            return value instanceof String text ? UUID.fromString(text) : null;
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private static Integer integer(Object value) {
        return value instanceof Number number ? number.intValue() : null;
    }

    private static BigDecimal decimal(Object value) {
        if (!(value instanceof Number number)) {
            return null;
        }
        try {
            return new BigDecimal(number.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static Instant instant(Object value) {
        try {
            return value instanceof String text ? Instant.parse(text) : null;
        } catch (DateTimeParseException e) {
            return null;
        }
    }
}
