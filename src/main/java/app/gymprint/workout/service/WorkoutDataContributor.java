package app.gymprint.workout.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.workout.domain.ActiveWorkout;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.PersonalRecord;
import app.gymprint.workout.domain.WeeklyStat;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.ActiveWorkoutRepository;
import app.gymprint.workout.repository.PersonalRecordRepository;
import app.gymprint.workout.repository.WeeklyStatRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenvertrag des Trainings (#64): Export der Einheiten mit Übungen und Sätzen und des aktiven Trainings in den
 * Feldern des Sync-Protokolls sowie der aktuellen Bestwerte (#67). Der Import (#94) legt fehlende Einheiten an,
 * überschreibt nie und löst keine Ereignisse aus; ist eine ID vergeben, bekommen Einheit, Übungen und Sätze neue. Ein
 * aktives Training und Bestwerte werden nicht importiert; nach dem Import rechnet {@link WorkoutRecalculation}
 * Bestleistungen und Bestwerte einmal neu. Bei der Kontolöschung wird alles gelöscht.
 */
@Component
class WorkoutDataContributor implements UserDataContributor {

    static final String SECTION = "workouts";
    static final String SESSION = "session";
    static final String ACTIVE = "activeWorkout";
    static final String RECORD = "personalRecord";
    static final String WEEK = "weeklyStat";

    private final WorkoutSessionRepository sessions;
    private final ActiveWorkoutRepository activeWorkouts;
    private final WorkoutSessionSyncHandler sessionHandler;
    private final ActiveWorkoutSyncHandler activeHandler;
    private final PersonalRecordRepository records;
    private final WorkoutRecalculation recalculation;
    private final WeeklyStatRepository weeklyStats;
    private final WeeklyStatsService weeklyStatsService;
    private final JsonMapper json;

    WorkoutDataContributor(
        WorkoutSessionRepository sessions,
        ActiveWorkoutRepository activeWorkouts,
        WorkoutSessionSyncHandler sessionHandler,
        ActiveWorkoutSyncHandler activeHandler,
        PersonalRecordRepository records,
        WorkoutRecalculation recalculation,
        WeeklyStatRepository weeklyStats,
        WeeklyStatsService weeklyStatsService,
        JsonMapper json
    ) {
        this.weeklyStats = weeklyStats;
        this.weeklyStatsService = weeklyStatsService;
        this.records = records;
        this.recalculation = recalculation;
        this.sessions = sessions;
        this.activeWorkouts = activeWorkouts;
        this.sessionHandler = sessionHandler;
        this.activeHandler = activeHandler;
        this.json = json;
    }

    @Override
    public int getOrder() {
        return UserDataOrder.WORKOUTS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(ActiveWorkout.class, WorkoutSession.class, LoggedSet.class, PersonalRecord.class, WeeklyStat.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        activeWorkouts.findByOwnerId(ownerId).flatMap(workout -> activeHandler.read(ownerId, workout.getId())).ifPresent(state -> {
            Map<String, Object> record = new LinkedHashMap<>(state);
            record.remove("version");
            writer.write(ACTIVE, record);
        });
        sessions
            .findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)
            .forEach(session -> {
                Map<String, Object> record = new LinkedHashMap<>();
                record.put("id", session.getId());
                record.putAll(WorkoutSessionSyncHandler.stateOf(session, json));
                writer.write(SESSION, record);
            });
        records
            .findAllByOwnerIdOrderByExerciseIdAscKindAscRepsAsc(ownerId)
            .forEach(best -> {
                Map<String, Object> record = new LinkedHashMap<>();
                record.put("id", best.getId());
                record.put("exerciseId", best.getExerciseId());
                record.put("trackingType", best.getTrackingType());
                record.put("kind", best.getKind());
                record.put("reps", best.getReps() == 0 ? null : best.getReps());
                record.put("value", best.getValue());
                record.put("unit", best.getUnit());
                record.put("sessionId", best.getSessionId());
                record.put("setId", best.getSetId());
                record.put("achievedAt", best.getAchievedAt());
                writer.write(RECORD, record);
            });
        weeklyStats
            .findAllByOwnerIdOrderByWeekStartAsc(ownerId)
            .forEach(week -> {
                Map<String, Object> record = new LinkedHashMap<>();
                record.put("id", week.getId());
                record.putAll(weeklyStatsService.stateOf(week));
                writer.write(WEEK, record);
            });
    }

    /** Gleiche ID bei der Person: schon vorhanden, nie überschrieben. Ungültige Einheiten zählen als Konflikt. */
    @Override
    @SuppressWarnings("unchecked")
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (Map<String, Object> record : (List<Map<String, Object>>) (List<?>) reader.read(SESSION, Map.class)) {
            UUID id;
            try {
                id = WorkoutCodec.uuid(record.get("id"), false);
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            if (id != null && sessions.existsByIdAndOwnerId(id, ownerId)) {
                existing++;
                continue;
            }
            boolean fresh = id == null || sessions.existsById(id);
            WorkoutSession session = new WorkoutSession(fresh ? UUID.randomUUID() : id, ownerId);
            try {
                for (String field : List.of("planId", "planName", "startedAt", "endedAt", "endCorrected", "rating", "note", "programDayId", "plannedFor", "gymId", "gymSource")) {
                    if (record.get(field) != null) {
                        sessionHandler.set(session, field, record.get(field));
                    }
                }
                Object exercises = record.get("exercises") == null ? List.of() : renumbered(record.get("exercises"));
                session.replaceExercises(sessionHandler.exercisesOf(ownerId, exercises));
                WorkoutSessionSyncHandler.checkTimes(session);
                if (mode == ImportMode.APPLY) {
                    sessionHandler.persist(session, SyncChangeKind.CREATED);
                }
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            created++;
        }
        if (mode == ImportMode.APPLY && created > 0) {
            recalculation.recalculate(ownerId);
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    /** Neue UUIDs für Übungen und Sätze, damit eine importierte Einheit nichts mit vorhandenen teilt. */
    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> renumbered(Object exercises) {
        if (!(exercises instanceof List<?> list)) {
            return List.of(Map.of("invalid", true));
        }
        List<Map<String, Object>> copy = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof Map<?, ?> map)) {
                return List.of(Map.of("invalid", true));
            }
            Map<String, Object> exercise = new LinkedHashMap<>((Map<String, Object>) map);
            exercise.put("id", UUID.randomUUID().toString());
            if (exercise.get("sets") instanceof List<?> sets) {
                List<Map<String, Object>> setCopies = new ArrayList<>();
                for (Object set : sets) {
                    if (!(set instanceof Map<?, ?> setMap)) {
                        return List.of(Map.of("invalid", true));
                    }
                    Map<String, Object> setCopy = new LinkedHashMap<>((Map<String, Object>) setMap);
                    setCopy.put("id", UUID.randomUUID().toString());
                    setCopy.remove("sessionExerciseId");
                    setCopies.add(setCopy);
                }
                exercise.put("sets", setCopies);
            }
            copy.add(exercise);
        }
        return copy;
    }

    @Override
    public void deleteAll(UUID ownerId) {
        activeWorkouts.deleteAllByOwnerId(ownerId);
        records.deleteAllByOwnerId(ownerId);
        weeklyStats.deleteAllByOwnerId(ownerId);
        sessions.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return sessions.countByOwnerId(ownerId) + activeWorkouts.countByOwnerId(ownerId) + records.countByOwnerId(ownerId) + weeklyStats.countByOwnerId(ownerId);
    }

    @Override
    public Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        return Map.of(UserDataStatistic.WORKOUTS, sessions.countByOwnerId(ownerId));
    }
}
