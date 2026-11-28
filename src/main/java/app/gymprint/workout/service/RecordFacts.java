package app.gymprint.workout.service;

import app.gymprint.workout.event.RecordDetail;
import app.gymprint.workout.repository.WorkoutStore;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Angaben zu neuen Bestleistungen für den Kontrahenten-Modus (#118, FR-33): bisheriger Wert (Plausibilität), Zahl
 * früherer Einheiten mit der Übung und Zeitpunkt des Satzes. Die Bestleistungen selbst kommen unverändert aus
 * {@link WorkoutMetrics#records}; ob sie mitgeteilt werden, entscheidet das Modul {@code rival}.
 */
final class RecordFacts {

    private RecordFacts() {}

    /**
     * @param exercises Übungen der Einheit bzw. des laufenden Trainings
     * @param rows Sätze früherer Einheiten dieser Übungen ({@link WorkoutStore#setsOf}, ohne Aufwärmsätze)
     * @param previous Bestwerte aus {@code rows}
     * @param records neue Bestleistungen gegenüber {@code previous}
     * @param names Name je Übungs-ID ({@link WorkoutMetrics.Exercise#key()}) als Momentaufnahme
     */
    static List<RecordDetail> details(
        List<WorkoutMetrics.Exercise> exercises,
        List<WorkoutStore.SetRow> rows,
        Map<String, WorkoutMetrics.Bests> previous,
        List<WorkoutMetrics.Record> records,
        Map<String, String> names
    ) {
        Map<UUID, Set<UUID>> sessions = new HashMap<>();
        for (WorkoutStore.SetRow row : rows) {
            sessions.computeIfAbsent(row.exerciseId(), id -> new HashSet<>()).add(row.sessionId());
        }
        Map<String, Instant> completed = new HashMap<>();
        for (WorkoutMetrics.Exercise exercise : exercises) {
            for (WorkoutMetrics.Set set : exercise.sets()) {
                if (set.completedAt() != null) {
                    completed.put(set.id(), set.completedAt());
                }
            }
        }
        List<RecordDetail> result = new ArrayList<>();
        for (WorkoutMetrics.Record record : records) {
            UUID exerciseId = UUID.fromString(record.key());
            result.add(
                new RecordDetail(
                    UUID.fromString(record.setId()),
                    exerciseId,
                    names.get(record.key()),
                    record.kind().wire(),
                    record.reps(),
                    record.value(),
                    record.kind().unit(),
                    WorkoutMetrics.previousValue(exercises, record, previous),
                    sessions.getOrDefault(exerciseId, Set.of()).size(),
                    completed.get(record.setId())
                )
            );
        }
        return result;
    }
}
