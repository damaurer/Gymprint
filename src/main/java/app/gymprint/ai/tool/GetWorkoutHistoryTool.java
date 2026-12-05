package app.gymprint.ai.tool;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.workout.service.WorkoutHistoryService;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_workout_history}: die letzten Einheiten als Kennzahlen (Standard 5, höchstens 20), Datum relativ zu heute
 * (ADR 0070), ohne Notizen und einzelne Sätze. Ohne Einheiten sagt das Ergebnis das ausdrücklich (FA-AI-05).
 */
@Component
@Order(30)
class GetWorkoutHistoryTool implements CoachTool {

    static final int DEFAULT_LIMIT = 5;

    private static final String SCHEMA = ToolSchema.object()
        .integer("limit", "Number of most recent workouts (default 5, at most 20).", 1, WorkoutHistoryService.MAX_SESSIONS)
        .toJson();

    private final WorkoutHistoryService history;
    private final ExerciseRefs refs;

    GetWorkoutHistoryTool(WorkoutHistoryService history, ExerciseRefs refs) {
        this.history = history;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "get_workout_history";
    }

    @Override
    public String description() {
        return "Returns the user's most recent completed workouts with key figures per exercise (work sets, volume, best set).";
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        int limit = request.arguments().integer("limit", DEFAULT_LIMIT, 1, WorkoutHistoryService.MAX_SESSIONS);
        List<WorkoutHistoryService.HistorySession> sessions = history.recent(request.ownerId(), limit);
        Set<UUID> ids = new LinkedHashSet<>();
        sessions.forEach(session -> session.exercises().forEach(exercise -> ids.add(exercise.exerciseId())));
        Map<UUID, ExerciseSummaryDto> known = refs.visible(ids, request.ownerId());
        List<Map<String, Object>> workouts = new ArrayList<>();
        for (WorkoutHistoryService.HistorySession session : sessions) {
            Map<String, Object> workout = new LinkedHashMap<>();
            LocalDate day = LocalDate.ofInstant(session.endedAt(), request.run().zone());
            workout.put("when", request.run().relativeDate(day));
            putIfPresent(workout, "plan", session.planName());
            workout.put("durationMinutes", Math.round(session.durationSeconds() / 60.0));
            workout.put("sets", session.setCount());
            workout.put("volumeKg", session.volumeKg().toPlainString());
            if (session.personalRecordCount() > 0) {
                workout.put("personalRecords", session.personalRecordCount());
            }
            List<Map<String, Object>> exercises = new ArrayList<>();
            for (WorkoutHistoryService.HistoryExercise exercise : session.exercises()) {
                Map<String, Object> item = new LinkedHashMap<>();
                ExerciseSummaryDto summary = known.get(exercise.exerciseId());
                if (summary != null) {
                    item.put("id", refs.id(summary, request.run()));
                    item.put("name", ExerciseRefs.name(summary, request.language()));
                } else {
                    item.put("name", exercise.name());
                }
                putIfPresent(item, "status", exercise.status());
                item.put("workSets", exercise.workSets());
                if (exercise.volumeKg().signum() > 0) {
                    item.put("volumeKg", exercise.volumeKg().toPlainString());
                }
                putIfPresent(item, "bestSet", bestSet(exercise));
                if (exercise.longestSeconds() != null && exercise.longestSeconds() > 0) {
                    item.put("longestSeconds", exercise.longestSeconds());
                }
                if (exercise.distanceMeters().signum() > 0) {
                    item.put("distanceM", exercise.distanceMeters().toPlainString());
                }
                exercises.add(item);
            }
            workout.put("exercises", exercises);
            workouts.add(workout);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("workouts", workouts);
        if (workouts.isEmpty()) {
            result.put("hint", "The user has no completed workouts yet. Do not invent any.");
        }
        return ToolResult.ok(result);
    }

    /**
     * Bestes Set als kurzer Text: mit Gewicht „85 kg x 6“, Körpergewicht „+10 kg x 8“ bzw. „8 reps“, Unterstützung
     * „assisted 20 kg x 8“.
     */
    static String bestSet(WorkoutHistoryService.HistoryExercise exercise) {
        BigDecimal weight = exercise.bestWeightKg();
        Integer reps = exercise.bestReps();
        if (weight == null && reps == null) {
            return null;
        }
        String repsText = reps == null ? "" : " x " + reps;
        if (TrackingType.REPS_ASSISTED.wire().equals(exercise.trackingType())) {
            return weight == null || weight.signum() == 0 ? (reps == null ? null : reps + " reps") : "assisted " + weight.toPlainString() + " kg" + repsText;
        }
        if (TrackingType.REPS_BODYWEIGHT.wire().equals(exercise.trackingType())) {
            return weight == null || weight.signum() == 0 ? (reps == null ? null : reps + " reps") : "+" + weight.toPlainString() + " kg" + repsText;
        }
        return weight == null ? null : weight.toPlainString() + " kg" + repsText;
    }

    static void putIfPresent(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }
}
