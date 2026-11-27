package app.gymprint.workout.service;

import app.gymprint.account.data.ImportIds;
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
import app.gymprint.workout.domain.SessionOrigin;
import app.gymprint.workout.domain.WeeklyStat;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.ActiveWorkoutRepository;
import app.gymprint.workout.repository.PersonalRecordRepository;
import app.gymprint.workout.repository.WeeklyStatRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import jakarta.persistence.EntityManager;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;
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
    private final EntityManager entityManager;

    WorkoutDataContributor(
        WorkoutSessionRepository sessions,
        ActiveWorkoutRepository activeWorkouts,
        WorkoutSessionSyncHandler sessionHandler,
        ActiveWorkoutSyncHandler activeHandler,
        PersonalRecordRepository records,
        WorkoutRecalculation recalculation,
        WeeklyStatRepository weeklyStats,
        WeeklyStatsService weeklyStatsService,
        JsonMapper json,
        EntityManager entityManager
    ) {
        this.entityManager = entityManager;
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
                record.put("origin", session.getOrigin().wire());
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

    /**
     * Gleiche ID bei der Person: schon vorhanden (gleicher Inhalt) oder Konflikt, nie überschrieben. Neue Einheiten
     * tragen die Herkunft {@link SessionOrigin#IMPORTED} und lösen keine Ereignisse aus (FA-RIVAL-10). Verweise auf
     * Pläne, Gyms und Übungen folgen den beim Import ersetzten IDs ({@link app.gymprint.account.data.ImportIds}); ist
     * die ID der Einheit oder eines Satzes vergeben, bekommen Einheit, Übungen und Sätze neue. Ungültige Einheiten
     * zählen als Konflikt.
     */
    @Override
    @SuppressWarnings("unchecked")
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        ImportIds ids = reader.ids();
        for (Map<String, Object> file : (List<Map<String, Object>>) (List<?>) reader.read(SESSION, Map.class)) {
            UUID id;
            Map<String, Object> record;
            try {
                id = WorkoutCodec.uuid(file.get("id"), false);
                record = resolved(file, ids);
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            Optional<WorkoutSession> current = id == null ? Optional.empty() : sessions.findByIdAndOwnerId(id, ownerId);
            if (current.isEmpty() && id != null) {
                // Schon einmal importiert, als die ID anderweitig vergeben war
                current = sessions.findByIdAndOwnerId(ImportIds.replacement(ownerId, id), ownerId);
            }
            if (current.isPresent()) {
                ids.map(id, current.get().getId());
                JsonNode fromFile = comparable(asStored(ownerId, record));
                if (carried(comparable(WorkoutSessionSyncHandler.stateOf(current.get(), json)), fromFile).equals(fromFile)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            UUID target = id == null ? UUID.randomUUID() : !sessions.existsById(id) ? id : ImportIds.replacement(ownerId, id);
            boolean replaced = !target.equals(id);
            Optional<WorkoutSession> session = build(ownerId, target, record, replaced);
            if (session.isEmpty() && !replaced) {
                // Übungs- oder Satz-IDs anderweitig vergeben: wie eine Kopie mit abgeleiteten IDs
                target = ImportIds.replacement(ownerId, id);
                session = build(ownerId, target, record, true);
            }
            if (session.isEmpty() || (replaced && sessions.existsById(target))) {
                conflicts++;
                continue;
            }
            WorkoutSession saved = sessionHandler.persistImported(session.get());
            ids.map(id, saved.getId());
            created++;
            // Große Sicherungen: der Persistenzkontext wüchse sonst mit jeder Einheit und jedes Flush würde langsamer
            entityManager.detach(saved);
        }
        if (mode == ImportMode.APPLY && created > 0) {
            recalculation.recalculate(ownerId);
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    private Optional<WorkoutSession> build(UUID ownerId, UUID id, Map<String, Object> record, boolean renumber) {
        WorkoutSession session = new WorkoutSession(id, ownerId);
        try {
            for (String field : List.of("planId", "planName", "startedAt", "endedAt", "endCorrected", "rating", "note", "programDayId", "plannedFor", "gymId", "gymSource")) {
                if (record.get(field) != null) {
                    sessionHandler.set(session, field, record.get(field));
                }
            }
            Object exercises = record.get("exercises") == null ? List.of() : renumbered(ownerId, record.get("exercises"), renumber);
            session.replaceExercises(sessionHandler.exercisesOf(ownerId, exercises));
            WorkoutSessionSyncHandler.checkTimes(session);
        } catch (GymprintException e) {
            return Optional.empty();
        }
        session.markImported();
        return Optional.of(session);
    }

    /**
     * Verweise auf Plan und Gym so, wie sie gespeichert würden: Ein gelöschter Plan oder ein Gym, das die Person nicht
     * (mehr) lesen kann (etwa das Homegym einer anderen Person nach Ende der Mitnutzung), wird beim Anlegen leer. Ohne
     * diesen Schritt zählte ein zweiter Import derselben Datei solche Einheiten als abweichend.
     */
    private Map<String, Object> asStored(UUID ownerId, Map<String, Object> record) {
        Map<String, Object> copy = new LinkedHashMap<>(record);
        WorkoutSession probe = new WorkoutSession(UUID.randomUUID(), ownerId);
        try {
            if (record.get("planId") != null) {
                sessionHandler.set(probe, "planId", record.get("planId"));
                copy.put("planId", probe.getPlanId());
            }
            if (record.get("gymId") != null) {
                sessionHandler.set(probe, "gymId", record.get("gymId"));
                copy.put("gymId", probe.getGymId());
            }
        } catch (GymprintException e) {
            return record;
        }
        return copy;
    }

    /** Verweise auf Plan, Gym und Übungen mit den beim Import ersetzten IDs. */
    @SuppressWarnings("unchecked")
    private static Map<String, Object> resolved(Map<String, Object> record, ImportIds ids) {
        Map<String, Object> copy = new LinkedHashMap<>(record);
        copy.computeIfPresent("planId", (key, value) -> ids.resolveWire(value));
        copy.computeIfPresent("gymId", (key, value) -> ids.resolveWire(value));
        if (copy.get("exercises") instanceof List<?> exercises) {
            List<Object> resolved = new ArrayList<>();
            for (Object item : exercises) {
                if (item instanceof Map<?, ?> map) {
                    Map<String, Object> exercise = new LinkedHashMap<>((Map<String, Object>) map);
                    exercise.computeIfPresent("exerciseId", (key, value) -> ids.resolveWire(value));
                    resolved.add(exercise);
                } else {
                    resolved.add(item);
                }
            }
            copy.put("exercises", resolved);
        }
        return copy;
    }

    /** Felder, die beim Vergleich mit einer vorhandenen Einheit nicht zählen: IDs (ggf. ersetzt), Herkunft, Korrektur. */
    private static final Set<String> NOT_COMPARED = Set.of("id", "sessionExerciseId", "setId", "sessionId", "planExerciseId", "origin", "revisedAt");

    /** Inhalt ohne IDs, Herkunft und Korrekturzeitpunkt, als JSON normalisiert (Zahlen und Zeitpunkte gleich gelesen). */
    /**
     * Nur die Felder, die die Datei trägt (#95): Eine LOCALlift-Sicherung kennt weder Kennzahlen noch ungenutzte
     * Satzfelder; was fehlt, zählt beim Vergleich nicht. Eine Gymprint-Sicherung trägt alle Felder.
     */
    private static JsonNode carried(JsonNode stored, JsonNode file) {
        if (stored instanceof ObjectNode object && file instanceof ObjectNode fileObject) {
            ObjectNode copy = object.deepCopy();
            copy.retain(fileObject.propertyNames());
            fileObject.propertyNames().forEach(name -> {
                if (copy.has(name)) {
                    copy.set(name, carried(copy.get(name), fileObject.get(name)));
                }
            });
            return copy;
        }
        if (stored instanceof ArrayNode array && file instanceof ArrayNode fileArray && array.size() == fileArray.size()) {
            ArrayNode copy = array.deepCopy();
            for (int i = 0; i < copy.size(); i++) {
                copy.set(i, carried(copy.get(i), fileArray.get(i)));
            }
            return copy;
        }
        return stored;
    }

    private JsonNode comparable(Map<String, Object> state) {
        JsonNode node = json.readTree(json.writeValueAsString(state));
        strip(node);
        return node;
    }

    private static void strip(JsonNode node) {
        if (node instanceof ObjectNode object) {
            object.remove(NOT_COMPARED);
            object.forEach(WorkoutDataContributor::strip);
        } else if (node instanceof ArrayNode array) {
            array.forEach(WorkoutDataContributor::strip);
        }
    }

    /**
     * Übungen und Sätze für eine neue Einheit, ohne den Verweis der Sätze auf ihre Übung. Mit {@code renumber} bekommen
     * sie aus Person und alter ID abgeleitete IDs ({@link ImportIds#replacement}), damit eine importierte Einheit nichts
     * mit vorhandenen teilt und ein zweiter Import dieselben IDs ergibt.
     */
    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> renumbered(UUID ownerId, Object exercises, boolean renumber) {
        if (!(exercises instanceof List<?> list)) {
            return List.of(Map.of("invalid", true));
        }
        List<Map<String, Object>> copy = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof Map<?, ?> map)) {
                return List.of(Map.of("invalid", true));
            }
            Map<String, Object> exercise = new LinkedHashMap<>((Map<String, Object>) map);
            if (renumber) {
                exercise.put("id", newId(ownerId, exercise.get("id")));
            }
            if (exercise.get("sets") instanceof List<?> sets) {
                List<Map<String, Object>> setCopies = new ArrayList<>();
                for (Object set : sets) {
                    if (!(set instanceof Map<?, ?> setMap)) {
                        return List.of(Map.of("invalid", true));
                    }
                    Map<String, Object> setCopy = new LinkedHashMap<>((Map<String, Object>) setMap);
                    if (renumber) {
                        setCopy.put("id", newId(ownerId, setCopy.get("id")));
                    }
                    setCopy.remove("sessionExerciseId");
                    setCopies.add(setCopy);
                }
                exercise.put("sets", setCopies);
            }
            copy.add(exercise);
        }
        return copy;
    }

    private static String newId(UUID ownerId, Object original) {
        try {
            UUID id = original instanceof String text ? UUID.fromString(text) : null;
            return (id == null ? UUID.randomUUID() : ImportIds.replacement(ownerId, id)).toString();
        } catch (IllegalArgumentException e) {
            return UUID.randomUUID().toString();
        }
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
