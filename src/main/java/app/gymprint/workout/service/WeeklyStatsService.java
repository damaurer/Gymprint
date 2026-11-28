package app.gymprint.workout.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WeeklyStat;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WeeklyStatRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.math.BigDecimal;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Wochenwerte (WeeklyStats, #77, ADR 0050) nach {@link StatisticsRules}: fortgeschrieben in derselben Transaktion wie
 * Abschluss, Korrektur und Löschen einer Einheit ({@link #refresh}), vollständig neu aufgebaut nach Import und
 * Zusammenführen ({@link WorkoutRecalculation}), bei neuer Regelversion ({@code WeeklyStatsJobs}) und wenn sich
 * Zeitzone oder Wochenbeginn der Person geändert haben (beim nächsten Schreiben oder Lesen). Jede geänderte Woche
 * meldet sich an die Änderungsfolge (Spiegel im Client, Entität {@link WeeklyStatSyncHandler#ENTITY}).
 */
@Service
public class WeeklyStatsService {

    private final WeeklyStatRepository stats;
    private final WorkoutSessionRepository sessions;
    private final UserSettingsService settings;
    private final UserProfileService profiles;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final WeeklyPlanSource program;
    private final JsonMapper json;

    WeeklyStatsService(
        WeeklyStatRepository stats,
        WorkoutSessionRepository sessions,
        // Einstellungen zählen über die UserDataRegistry auch Einheiten; ohne @Lazy entstünde ein Kreis
        @Lazy UserSettingsService settings,
        UserProfileService profiles,
        ExerciseService exercises,
        SyncChangeRecorder changes,
        // Geplante Einheiten aus dem Programm (#106); das Programm liest selbst Einheiten, daher @Lazy
        @Lazy WeeklyPlanSource program,
        JsonMapper json
    ) {
        this.stats = stats;
        this.sessions = sessions;
        this.settings = settings;
        this.profiles = profiles;
        this.exercises = exercises;
        this.changes = changes;
        this.program = program;
        this.json = json;
    }

    /** Grundlage der Wochen: Zeitzone aus dem Profil (sonst UTC) und Wochenbeginn aus den Einstellungen. */
    public record Basis(ZoneId zone, int weekStartDay) {}

    public Basis basis(UUID ownerId) {
        return new Basis(zoneOf(profiles.get(ownerId).getTimeZone()), settings.weekStart(ownerId));
    }

    static ZoneId zoneOf(String id) {
        if (id == null || id.isBlank()) {
            return ZoneOffset.UTC;
        }
        try {
            return ZoneId.of(id);
        } catch (DateTimeException e) {
            return ZoneOffset.UTC;
        }
    }

    /**
     * Rechnet die Wochen neu, in denen die Einheiten jetzt oder vor der Korrektur enden. Ist die Grundlage veraltet,
     * baut es alle Wochen neu auf.
     */
    @Transactional
    public void refresh(UUID ownerId, Collection<Instant> endedAts) {
        Basis basis = basis(ownerId);
        if (outdated(ownerId, basis)) {
            rebuild(ownerId, basis);
            return;
        }
        Set<LocalDate> weeks = new TreeSet<>();
        endedAts.forEach(endedAt -> weeks.add(StatisticsRules.weekOf(endedAt, basis.zone(), basis.weekStartDay())));
        for (LocalDate week : weeks) {
            Instant from = week.atStartOfDay(basis.zone()).toInstant();
            Instant to = week.plusWeeks(1).atStartOfDay(basis.zone()).toInstant();
            List<WorkoutSession> inWeek = sessions.findAllByOwnerIdAndEndedAtGreaterThanEqualAndEndedAtLessThanOrderByEndedAtAscIdAsc(ownerId, from, to);
            store(ownerId, basis, week, inWeek, mainGroups(ownerId, inWeek), stats.findByIdAndOwnerId(WeeklyStat.idOf(ownerId, week), ownerId));
        }
    }

    /** Wochen der Einheit nach Abschluss, Korrektur oder Löschen. */
    void refresh(WorkoutSession session) {
        List<Instant> endedAts = new ArrayList<>();
        endedAts.add(session.getEndedAt());
        session.getEndedAtBefore().ifPresent(endedAts::add);
        refresh(session.getOwnerId(), endedAts);
    }

    /** Alle Wochen der Person neu (Import, Zusammenführen, neue Regelversion). */
    @Transactional
    public void rebuild(UUID ownerId) {
        rebuild(ownerId, basis(ownerId));
    }

    /** Wochen auf aktueller Grundlage, aufsteigend; baut vorher neu auf, wenn nötig. */
    @Transactional
    public List<WeeklyStat> current(UUID ownerId, Basis basis) {
        if (outdated(ownerId, basis)) {
            rebuild(ownerId, basis);
        }
        return stats.findAllByOwnerIdOrderByWeekStartAsc(ownerId);
    }

    /**
     * Veraltet sind Wochen nach älterer Regel oder Grundlage, und auch gar keine Wochen: Einheiten von vor #77 hätten
     * sonst nach der ersten neuen Einheit nur deren Woche, und der Hintergrundjob übersähe die Person (er sucht nur
     * Personen ohne Woche der aktuellen Regel). Ohne Einheiten ist der Neuaufbau eine leere Abfrage.
     */
    private boolean outdated(UUID ownerId, Basis basis) {
        return stats
            .findFirstByOwnerIdOrderByWeekStartAsc(ownerId)
            .map(
                first ->
                    first.getRulesVersion() != StatisticsRules.RULES_VERSION ||
                    first.getWeekStartDay() != basis.weekStartDay() ||
                    !first.getZone().equals(basis.zone().getId())
            )
            .orElse(true);
    }

    private void rebuild(UUID ownerId, Basis basis) {
        List<WorkoutSession> all = sessions.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId);
        Map<UUID, String> groups = mainGroups(ownerId, all);
        Map<LocalDate, List<WorkoutSession>> byWeek = new TreeMap<>();
        for (WorkoutSession session : all) {
            byWeek.computeIfAbsent(StatisticsRules.weekOf(session.getEndedAt(), basis.zone(), basis.weekStartDay()), key -> new ArrayList<>()).add(session);
        }
        Map<LocalDate, WeeklyStat> existing = new HashMap<>();
        stats.findAllByOwnerIdOrderByWeekStartAsc(ownerId).forEach(stat -> existing.put(stat.getWeekStart(), stat));
        for (WeeklyStat stale : existing.values()) {
            if (!byWeek.containsKey(stale.getWeekStart())) {
                delete(stale);
            }
        }
        byWeek.forEach((week, inWeek) -> store(ownerId, basis, week, inWeek, groups, Optional.ofNullable(existing.get(week))));
    }

    private void store(UUID ownerId, Basis basis, LocalDate week, List<WorkoutSession> inWeek, Map<UUID, String> groups, Optional<WeeklyStat> existing) {
        if (inWeek.isEmpty()) {
            existing.ifPresent(this::delete);
            return;
        }
        Map<String, String> mainGroups = new HashMap<>();
        groups.forEach((id, group) -> mainGroups.put(id.toString(), group));
        StatisticsRules.Week values = StatisticsRules.week(
            week,
            inWeek
                .stream()
                .map(session -> new StatisticsRules.SessionInput(session.getEndedAt(), session.getTotals(), SessionCalculator.metricsOf(session, json)))
                .toList(),
            mainGroups
        ).withPlannedCount(program.plannedCount(ownerId, week).orElse(null));
        boolean created = existing.isEmpty();
        WeeklyStat stat = existing.orElseGet(() -> new WeeklyStat(WeeklyStat.idOf(ownerId, week), ownerId, week));
        boolean changed = stat.change(
            basis.zone().getId(),
            basis.weekStartDay(),
            StatisticsRules.RULES_VERSION,
            values.sessionCount(),
            values.plannedCount(),
            values.durationSeconds(),
            values.strengthSeconds(),
            values.intervalSeconds(),
            values.enduranceSeconds(),
            values.activeSeconds(),
            values.setCount(),
            values.volumeKg(),
            values.distanceMeters(),
            values.personalRecordCount(),
            values.planFulfillmentSum(),
            values.planFulfillmentCount(),
            json.writeValueAsString(values.muscleGroups())
        );
        if (created || changed) {
            WeeklyStat saved = stats.saveAndFlush(stat);
            changes.record(ownerId, WeeklyStatSyncHandler.ENTITY, saved.getId(), created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, saved.getVersion());
        }
    }

    private void delete(WeeklyStat stat) {
        stats.deleteByIdAndOwnerId(stat.getId(), stat.getOwnerId());
        changes.record(stat.getOwnerId(), WeeklyStatSyncHandler.ENTITY, stat.getId(), SyncChangeKind.DELETED, stat.getVersion() + 1);
    }

    private Map<UUID, String> mainGroups(UUID ownerId, List<WorkoutSession> list) {
        Set<UUID> ids = new HashSet<>();
        for (WorkoutSession session : list) {
            for (SessionExercise exercise : session.getExercises()) {
                ids.add(exercise.getExerciseId());
            }
        }
        return exercises.mainMuscleGroups(ownerId, ids);
    }

    /** Werte einer Woche für die Regeln (Spiegel und Abfragen). */
    StatisticsRules.Week valuesOf(WeeklyStat stat) {
        List<StatisticsRules.MuscleGroupValues> groups = new ArrayList<>();
        for (Map<String, Object> item : WorkoutCodec.jsonList(json, stat.getMuscleGroups())) {
            groups.add(
                new StatisticsRules.MuscleGroupValues(
                    String.valueOf(item.get("group")),
                    ((Number) item.get("sets")).intValue(),
                    new BigDecimal(item.get("volumeKg").toString())
                )
            );
        }
        return new StatisticsRules.Week(
            stat.getWeekStart(),
            stat.getSessionCount(),
            stat.getPlannedCount(),
            stat.getDurationSeconds(),
            stat.getStrengthSeconds(),
            stat.getIntervalSeconds(),
            stat.getEnduranceSeconds(),
            stat.getActiveSeconds(),
            stat.getSetCount(),
            stat.getVolumeKg(),
            stat.getDistanceMeters(),
            stat.getPersonalRecordCount(),
            stat.getPlanFulfillmentSum(),
            stat.getPlanFulfillmentCount(),
            groups
        );
    }

    /** Felder wie im Sync-Protokoll und im Export. */
    Map<String, Object> stateOf(WeeklyStat stat) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("weekStart", stat.getWeekStart().toString());
        fields.put("zone", stat.getZone());
        fields.put("weekStartDay", stat.getWeekStartDay());
        fields.put("rulesVersion", stat.getRulesVersion());
        fields.put("sessionCount", stat.getSessionCount());
        fields.put("plannedCount", stat.getPlannedCount());
        fields.put("durationSeconds", stat.getDurationSeconds());
        fields.put("strengthSeconds", stat.getStrengthSeconds());
        fields.put("intervalSeconds", stat.getIntervalSeconds());
        fields.put("enduranceSeconds", stat.getEnduranceSeconds());
        fields.put("activeSeconds", stat.getActiveSeconds());
        fields.put("setCount", stat.getSetCount());
        fields.put("volumeKg", stat.getVolumeKg());
        fields.put("distanceMeters", stat.getDistanceMeters());
        fields.put("personalRecordCount", stat.getPersonalRecordCount());
        fields.put("planFulfillmentSum", stat.getPlanFulfillmentSum());
        fields.put("planFulfillmentCount", stat.getPlanFulfillmentCount());
        fields.put("muscleGroups", WorkoutCodec.jsonList(json, stat.getMuscleGroups()));
        return fields;
    }
}
