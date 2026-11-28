package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.workout.domain.ExerciseStatus;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Trainingsverlauf als Kennzahlen (#99, Werkzeug {@code get_workout_history} des KI-Trainers, FA-AI-05): je Einheit
 * Ende, Dauer, Sätze und Volumen, je Übung Arbeitssätze, Volumen und das beste Set nach den Regeln aus {@link WorkoutMetrics}. Keine Notizen, keine
 * einzelnen Sätze, keine Rohdaten.
 */
@Service
public class WorkoutHistoryService {

    /** Höchstzahl Einheiten je Abfrage. */
    public static final int MAX_SESSIONS = 20;

    private static final Set<TrackingType> WITH_REPS = Set.of(TrackingType.REPS_WEIGHT, TrackingType.REPS_BODYWEIGHT, TrackingType.REPS_ASSISTED);

    private final WorkoutSessionRepository sessions;

    WorkoutHistoryService(WorkoutSessionRepository sessions) {
        this.sessions = sessions;
    }

    /**
     * Eine Übung einer Einheit; {@code status} {@code skipped}, {@code replaced}, {@code added} oder {@code null}.
     * {@code bestWeightKg}/{@code bestReps} beschreiben das beste Set nach {@link WorkoutMetrics#bestSet} (bei
     * Unterstützung die geringste), {@code longestSeconds} nur beim Halten.
     */
    public record HistoryExercise(
        UUID exerciseId,
        String name,
        String trackingType,
        String status,
        int workSets,
        BigDecimal volumeKg,
        BigDecimal bestWeightKg,
        Integer bestReps,
        Integer longestSeconds,
        BigDecimal distanceMeters
    ) {}

    public record HistorySession(Instant endedAt, String planName, int durationSeconds, int setCount, BigDecimal volumeKg, int personalRecordCount, List<HistoryExercise> exercises) {}

    /** Die letzten {@code limit} abgeschlossenen Einheiten (1 bis {@link #MAX_SESSIONS}), neueste zuerst. */
    @Transactional(readOnly = true)
    public List<HistorySession> recent(UUID ownerId, int limit) {
        int size = Math.clamp(limit, 1, MAX_SESSIONS);
        List<HistorySession> result = new ArrayList<>();
        for (WorkoutSession session : sessions.findByOwnerIdAndEndedAtIsNotNullOrderByEndedAtDescIdDesc(ownerId, PageRequest.of(0, size))) {
            var totals = session.getTotals();
            result.add(
                new HistorySession(
                    session.getEndedAt(),
                    session.getPlanName(),
                    totals == null ? 0 : totals.durationSeconds(),
                    totals == null ? 0 : totals.setCount(),
                    totals == null || totals.volumeKg() == null ? BigDecimal.ZERO : totals.volumeKg().stripTrailingZeros(),
                    totals == null ? 0 : totals.personalRecordCount(),
                    exercises(session)
                )
            );
        }
        return List.copyOf(result);
    }

    /** Höchstzahl Einheiten für die Auswertung eines Programms (#107). */
    public static final int MAX_PROGRAM_SESSIONS = 120;

    /** Eine Einheit für die Auswertung eines Programms (#107): Plan, Programmtag und Übungen mit bestem Satz. */
    /** {@code rating}: Bewertung der Einheit 1 bis 5 (FA-RES-03), leer ohne Bewertung. */
    public record ProgramHistorySession(Instant endedAt, UUID planId, UUID programDayId, List<HistoryExercise> exercises, Integer rating) {}

    /**
     * Abgeschlossene Einheiten ab {@code from} (höchstens {@link #MAX_PROGRAM_SESSIONS}), älteste zuerst; für die
     * Auswertung eines Programms (Trainingstreue, Steigerung, Stagnation, Überspringen, FA-PROG-09).
     */
    @Transactional(readOnly = true)
    public List<ProgramHistorySession> since(UUID ownerId, Instant from) {
        List<ProgramHistorySession> result = new ArrayList<>();
        for (WorkoutSession session : sessions.findByOwnerIdAndEndedAtGreaterThanEqualOrderByEndedAtDescIdDesc(ownerId, from, PageRequest.of(0, MAX_PROGRAM_SESSIONS))) {
            result.add(new ProgramHistorySession(session.getEndedAt(), session.getPlanId(), session.getProgramDayId(), exercises(session), session.getRating()));
        }
        java.util.Collections.reverse(result);
        return List.copyOf(result);
    }

    private static List<HistoryExercise> exercises(WorkoutSession session) {
        List<HistoryExercise> exercises = new ArrayList<>();
        for (SessionExercise exercise : session.getExercises()) {
            // Kennzahlen nur nach den Regeln aus WorkoutMetrics (ADR 0040): einseitig zählen Paare, Volumen nur
            // bei Wiederholungen mit Gewicht, bestes Set je Erfassungsart
            TrackingType type = exercise.getTrackingType() == null ? TrackingType.REPS_WEIGHT : exercise.getTrackingType();
            List<WorkoutMetrics.Set> sets = exercise.getSets().stream().map(WorkoutHistoryService::metricsSet).toList();
            WorkoutMetrics.Summary summary = WorkoutMetrics.summary(type, sets);
            WorkoutMetrics.Set best = WITH_REPS.contains(type) || type == TrackingType.WEIGHT_DISTANCE ? WorkoutMetrics.bestSet(type, sets) : null;
            ExerciseStatus status = exercise.getStatus();
            exercises.add(
                new HistoryExercise(
                    exercise.getExerciseId(),
                    exercise.getExerciseName(),
                    type.wire(),
                    status == null ? null : status.wire(),
                    summary.setCount(),
                    summary.volumeKg() == null ? BigDecimal.ZERO : summary.volumeKg().stripTrailingZeros(),
                    best == null || best.weightKg() == null ? null : best.weightKg().stripTrailingZeros(),
                    best == null ? null : best.reps(),
                    summary.longestSeconds(),
                    summary.distanceMeters() == null ? BigDecimal.ZERO : summary.distanceMeters().stripTrailingZeros()
                )
            );
        }
        return List.copyOf(exercises);
    }

    private static WorkoutMetrics.Set metricsSet(LoggedSet set) {
        return new WorkoutMetrics.Set(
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
        );
    }
}
