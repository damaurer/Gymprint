package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.SessionTotals;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.repository.WorkoutStore;
import app.gymprint.workout.repository.WorkoutStore.RecordColumn;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import org.springframework.stereotype.Component;

/**
 * Kennzahlen und Bestleistungen einer Einheit auf dem Server (#64). Vorläufige Regeln, bis #67 sie mit gemeinsamen
 * Fällen für Client und Server festlegt (Planerfüllung, Tempo, geschätztes Maximum, Bestleistungen mit Löschen).
 *
 * <ul>
 *   <li>Aktive Zeit je Satz (FR-28): Start bis Abschluss, sonst seine Dauer, sonst {@link #SECONDS_PER_SET}; höchstens
 *       die Gesamtdauer. Pause = Dauer minus aktive Zeit.
 *   <li>Volumen nur bei Wiederholungen mit Gewicht, ohne Aufwärmsätze (FR-25, FA-LOG-05).
 *   <li>Bestleistung: Der beste Wert einer Übung in der Einheit übertrifft den bisher besten Wert aus früheren Einheiten
 *       (ohne Aufwärmsätze). Ohne frühere Einheit mit der Übung gibt es keine Bestleistung.
 * </ul>
 */
@Component
public class SessionCalculator {

    /** Ausführungszeit eines Satzes ohne Zeitangaben (FR-28, wie {@code PlanDuration.SECONDS_PER_SET}). */
    public static final int SECONDS_PER_SET = 45;

    private static final Set<TrackingType> TIMED = EnumSet.of(TrackingType.HOLD_TIME, TrackingType.INTERVAL, TrackingType.ENDURANCE, TrackingType.WEIGHT_DISTANCE);

    /** Art der Bestleistung je Erfassungsart; Unterstützung fehlt, weil dort weniger besser ist (#67). */
    private record RecordRule(String kind, String unit, RecordColumn column, Function<LoggedSet, BigDecimal> value) {}

    private static final Map<TrackingType, RecordRule> RULES = Map.of(
        TrackingType.REPS_WEIGHT,
        new RecordRule("heaviest_weight", "kg", RecordColumn.WEIGHT_KG, LoggedSet::getWeightKg),
        TrackingType.REPS_BODYWEIGHT,
        new RecordRule("most_reps", "reps", RecordColumn.REPS, set -> set.getReps() == null ? null : BigDecimal.valueOf(set.getReps())),
        TrackingType.HOLD_TIME,
        new RecordRule("longest_hold", "s", RecordColumn.DURATION_SECONDS, set -> set.getDurationSeconds() == null ? null : BigDecimal.valueOf(set.getDurationSeconds())),
        TrackingType.ENDURANCE,
        new RecordRule("longest_distance", "m", RecordColumn.DISTANCE_METERS, LoggedSet::getDistanceMeters),
        TrackingType.WEIGHT_DISTANCE,
        new RecordRule("longest_distance", "m", RecordColumn.DISTANCE_METERS, LoggedSet::getDistanceMeters),
        TrackingType.INTERVAL,
        new RecordRule("most_rounds", "rounds", RecordColumn.ROUNDS, set -> set.getRounds() == null ? null : BigDecimal.valueOf(set.getRounds()))
    );

    private final WorkoutStore store;

    SessionCalculator(WorkoutStore store) {
        this.store = store;
    }

    /** Kennzahlen aus Zeiten und Sätzen; die Zahl der Bestleistungen bleibt, wie sie beim Abschluss ermittelt wurde. */
    public static SessionTotals totals(WorkoutSession session) {
        // Begrenzt auf int: Ein Start Jahrzehnte zurück (falsche Geräteuhr) ergäbe sonst negative Dauer und Pause
        int duration = (int) Math.min(Integer.MAX_VALUE, Math.max(0, Duration.between(session.getStartedAt(), session.getEndedAt()).toSeconds()));
        long active = 0;
        int sets = 0;
        BigDecimal volume = BigDecimal.ZERO;
        int work = 0;
        BigDecimal distance = BigDecimal.ZERO;
        for (SessionExercise exercise : session.getExercises()) {
            for (LoggedSet set : exercise.getSets()) {
                sets++;
                active += activeSeconds(set);
                if (exercise.getTrackingType() == TrackingType.REPS_WEIGHT && set.getSetType() != SetType.WARMUP && set.getWeightKg() != null && set.getReps() != null) {
                    volume = volume.add(set.getWeightKg().multiply(BigDecimal.valueOf(set.getReps())));
                }
                if (TIMED.contains(exercise.getTrackingType()) && set.getDurationSeconds() != null) {
                    work += set.getDurationSeconds();
                }
                if (set.getDistanceMeters() != null) {
                    distance = distance.add(set.getDistanceMeters());
                }
            }
        }
        int activeSeconds = (int) Math.min(active, duration);
        return new SessionTotals(duration, activeSeconds, duration - activeSeconds, sets, volume, work, distance, session.getTotals().personalRecordCount());
    }

    private static long activeSeconds(LoggedSet set) {
        if (set.getStartedAt() != null && set.getCompletedAt() != null) {
            return Duration.between(set.getStartedAt(), set.getCompletedAt()).toSeconds();
        }
        if (set.getDurationSeconds() != null) {
            return set.getDurationSeconds();
        }
        return SECONDS_PER_SET;
    }

    /** Neue Bestleistungen der Einheit gegenüber früheren Einheiten der Person, je Übung und Erfassungsart höchstens eine. */
    public List<PersonalRecordAchieved> records(WorkoutSession session) {
        Map<String, LoggedSet> best = new LinkedHashMap<>();
        Map<String, SessionExercise> exercises = new LinkedHashMap<>();
        for (SessionExercise exercise : session.getExercises()) {
            RecordRule rule = RULES.get(exercise.getTrackingType());
            if (rule == null) {
                continue;
            }
            String key = exercise.getExerciseId() + "/" + exercise.getTrackingType().wire();
            for (LoggedSet set : exercise.getSets()) {
                BigDecimal value = set.getSetType() == SetType.WARMUP ? null : rule.value().apply(set);
                if (value == null) {
                    continue;
                }
                LoggedSet current = best.get(key);
                if (current == null || value.compareTo(rule.value().apply(current)) > 0) {
                    best.put(key, set);
                    exercises.put(key, exercise);
                }
            }
        }
        List<PersonalRecordAchieved> records = new ArrayList<>();
        for (Map.Entry<String, LoggedSet> entry : best.entrySet()) {
            SessionExercise exercise = exercises.get(entry.getKey());
            RecordRule rule = RULES.get(exercise.getTrackingType());
            BigDecimal value = rule.value().apply(entry.getValue());
            UUID exerciseId = exercise.getExerciseId();
            Optional<BigDecimal> previous = store.previousBest(
                session.getOwnerId(),
                exerciseId,
                exercise.getTrackingType().wire(),
                rule.column(),
                session.getId(),
                session.getStartedAt()
            );
            if (previous.isPresent() && value.compareTo(previous.get()) > 0) {
                records.add(new PersonalRecordAchieved(session.getOwnerId(), session.getId(), entry.getValue().getId(), exerciseId, rule.kind(), value, rule.unit()));
            }
        }
        return records;
    }
}
