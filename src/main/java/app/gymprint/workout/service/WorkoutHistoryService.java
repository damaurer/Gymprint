package app.gymprint.workout.service;

import app.gymprint.workout.domain.ExerciseStatus;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Trainingsverlauf als Kennzahlen (#99, Werkzeug {@code get_workout_history} des KI-Trainers, FA-AI-05): je Einheit
 * Ende, Dauer, Sätze und Volumen, je Übung Arbeitssätze, Volumen und der schwerste Satz. Keine Notizen, keine
 * einzelnen Sätze, keine Rohdaten.
 */
@Service
public class WorkoutHistoryService {

    /** Höchstzahl Einheiten je Abfrage. */
    public static final int MAX_SESSIONS = 20;

    private final WorkoutSessionRepository sessions;

    WorkoutHistoryService(WorkoutSessionRepository sessions) {
        this.sessions = sessions;
    }

    /** Eine Übung einer Einheit; {@code status} {@code skipped}, {@code replaced}, {@code added} oder {@code null}. */
    public record HistoryExercise(UUID exerciseId, String name, String trackingType, String status, int workSets, BigDecimal volumeKg, BigDecimal topWeightKg, Integer topReps) {}

    public record HistorySession(Instant endedAt, String planName, int durationSeconds, int setCount, BigDecimal volumeKg, int personalRecordCount, List<HistoryExercise> exercises) {}

    /** Die letzten {@code limit} abgeschlossenen Einheiten (1 bis {@link #MAX_SESSIONS}), neueste zuerst. */
    @Transactional(readOnly = true)
    public List<HistorySession> recent(UUID ownerId, int limit) {
        int size = Math.clamp(limit, 1, MAX_SESSIONS);
        List<HistorySession> result = new ArrayList<>();
        for (WorkoutSession session : sessions.findByOwnerIdAndEndedAtIsNotNullOrderByEndedAtDescIdDesc(ownerId, PageRequest.of(0, size))) {
            List<HistoryExercise> exercises = new ArrayList<>();
            for (SessionExercise exercise : session.getExercises()) {
                int work = 0;
                BigDecimal volume = BigDecimal.ZERO;
                LoggedSet top = null;
                for (LoggedSet set : exercise.getSets()) {
                    if (set.getSetType() == SetType.WARMUP) {
                        continue;
                    }
                    work++;
                    if (set.getWeightKg() != null && set.getReps() != null) {
                        volume = volume.add(set.getWeightKg().multiply(BigDecimal.valueOf(set.getReps())));
                        if (top == null || set.getWeightKg().compareTo(top.getWeightKg()) > 0) {
                            top = set;
                        }
                    }
                }
                ExerciseStatus status = exercise.getStatus();
                exercises.add(
                    new HistoryExercise(
                        exercise.getExerciseId(),
                        exercise.getExerciseName(),
                        exercise.getTrackingType() == null ? null : exercise.getTrackingType().wire(),
                        status == null ? null : status.wire(),
                        work,
                        volume.stripTrailingZeros(),
                        top == null ? null : top.getWeightKg().stripTrailingZeros(),
                        top == null ? null : top.getReps()
                    )
                );
            }
            var totals = session.getTotals();
            result.add(
                new HistorySession(
                    session.getEndedAt(),
                    session.getPlanName(),
                    totals == null ? 0 : totals.durationSeconds(),
                    totals == null ? 0 : totals.setCount(),
                    totals == null || totals.volumeKg() == null ? BigDecimal.ZERO : totals.volumeKg().stripTrailingZeros(),
                    totals == null ? 0 : totals.personalRecordCount(),
                    List.copyOf(exercises)
                )
            );
        }
        return List.copyOf(result);
    }
}
