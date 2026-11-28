package app.gymprint.workout.service;

import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.nutrition.service.NutritionStatistics;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.domain.PersonalRecord;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.repository.PersonalRecordRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository.SessionSummary;
import app.gymprint.workout.repository.WorkoutStore;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenreihen der Statistik (#77, docs/02 §3.4 Statistik, ADR 0050). Kennzahlen und Wochenreihen lesen nur die
 * Wochenwerte ({@link WeeklyStatsService}), der Verlauf je Übung die Sätze über den Index
 * {@code (owner_id, exercise_id, performed_at)}. Tage und Wochen gelten in der Zeitzone der Person (Profil, sonst UTC).
 * Dieselben Methoden nutzt später der Agent (FA-STAT-15). Gezeichnet wird im Client (#78, #79).
 */
@Service
public class StatisticsService {

    /** Längste Einheit, die der Verlauf je Übung über den Start der Einheit findet. */
    static final Duration MAX_SESSION = Duration.ofDays(7);

    private final WeeklyStatsService weeklyStats;
    private final WorkoutSessionRepository sessions;
    private final WorkoutStore store;
    private final PersonalRecordRepository records;
    private final ExerciseService exercises;
    private final NutritionStatistics nutrition;
    private final WeeklyPlanSource program;
    private final Clock clock;
    private final JsonMapper json;

    StatisticsService(
        WeeklyStatsService weeklyStats,
        WorkoutSessionRepository sessions,
        WorkoutStore store,
        PersonalRecordRepository records,
        ExerciseService exercises,
        NutritionStatistics nutrition,
        @org.springframework.context.annotation.Lazy WeeklyPlanSource program,
        Clock clock,
        JsonMapper json
    ) {
        this.weeklyStats = weeklyStats;
        this.sessions = sessions;
        this.store = store;
        this.records = records;
        this.exercises = exercises;
        this.nutrition = nutrition;
        this.program = program;
        this.clock = clock;
        this.json = json;
    }

    public static StatisticsRules.Period period(String value) {
        return StatisticsRules.Period.parse(value == null ? StatisticsRules.Period.WEEKS_4.wire() : value).orElseThrow(WorkoutErrors::invalid);
    }

    // --- Kennzahlen und Wochenreihen ---

    /**
     * @param previousRange gleich langer Zeitraum davor, {@code null} für „gesamt“ (dann auch {@code previousKpis} und
     *     {@code change})
     * @param streak aktueller Wochen-Streak über alle Wochen (Klärung #23 Punkt 10)
     * @param weeks alle Wochen des Zeitraums, auch ohne Einheiten
     * @param muscles Sätze je Hauptmuskelgruppe im Zeitraum mit Hinweis auf vernachlässigte Gruppen
     */
    public record SummaryDto(
        String period,
        String zone,
        int weekStart,
        LocalDate today,
        StatisticsRules.Range range,
        StatisticsRules.Range previousRange,
        StatisticsRules.Kpis kpis,
        StatisticsRules.Kpis previousKpis,
        StatisticsRules.Change change,
        StatisticsRules.Streak streak,
        int weeklyTarget,
        List<StatisticsRules.SeriesWeek> weeks,
        List<StatisticsRules.MuscleShare> muscles
    ) {}

    /** Kennzahlen mit Vorperiode (FA-STAT-02), Reihen je Woche (FA-STAT-03 bis -05, -09), Muskelgruppen (FA-STAT-06). */
    @Transactional
    public SummaryDto summary(UUID ownerId, StatisticsRules.Period period) {
        WeeklyStatsService.Basis basis = weeklyStats.basis(ownerId);
        List<StatisticsRules.Week> all = weeklyStats.current(ownerId, basis).stream().map(weeklyStats::valuesOf).toList();
        LocalDate today = clock.instant().atZone(basis.zone()).toLocalDate();
        LocalDate currentWeek = DashboardRules.weekStart(today, basis.weekStartDay());
        // Wochen ohne gespeicherte Werte: geplante Einheiten der laufenden Woche, ohne Programm eine (#106)
        int target = program.plannedCount(ownerId, currentWeek).orElse(DashboardRules.DEFAULT_WEEKLY_TARGET);
        LocalDate first = all.isEmpty() ? null : all.getFirst().weekStart();
        StatisticsRules.Range range = StatisticsRules.range(period, today, basis.weekStartDay(), first);
        StatisticsRules.Range previousRange = StatisticsRules.previous(period, range);
        List<StatisticsRules.SeriesWeek> weeks = StatisticsRules.series(all, range, target);
        StatisticsRules.Kpis kpis = StatisticsRules.kpis(weeks, currentWeek, first);
        List<StatisticsRules.SeriesWeek> previousWeeks = previousRange == null ? null : StatisticsRules.series(all, previousRange, target);
        StatisticsRules.Kpis previousKpis = previousWeeks == null ? null : StatisticsRules.kpis(previousWeeks, currentWeek, first);
        return new SummaryDto(
            period.wire(),
            basis.zone().getId(),
            basis.weekStartDay(),
            today,
            range,
            previousRange,
            kpis,
            previousKpis,
            previousKpis == null ? null : StatisticsRules.change(kpis, previousKpis),
            StatisticsRules.streak(all, currentWeek, target),
            target,
            weeks,
            StatisticsRules.muscles(weeks, previousWeeks)
        );
    }

    // --- Aktivitätskalender ---

    /** Ein Tag mit Training (FA-STAT-08): Einheiten, Trainingszeit und die Einheiten zum Öffnen. */
    public record CalendarDay(LocalDate date, int sessionCount, int durationSeconds, List<UUID> sessionIds) {}

    /** Nur Tage mit Training, aufsteigend. */
    public record CalendarDto(String period, String zone, LocalDate from, LocalDate to, List<CalendarDay> days) {}

    @Transactional
    public CalendarDto calendar(UUID ownerId, StatisticsRules.Period period) {
        WeeklyStatsService.Basis basis = weeklyStats.basis(ownerId);
        StatisticsRules.Range range = rangeOf(ownerId, period, basis);
        Map<LocalDate, List<SessionSummary>> byDay = new TreeMap<>();
        for (SessionSummary session : sessions.findSummariesEndedBetween(ownerId, start(range.from(), basis), start(range.to().plusDays(1), basis))) {
            byDay.computeIfAbsent(session.getEndedAt().atZone(basis.zone()).toLocalDate(), day -> new ArrayList<>()).add(session);
        }
        List<CalendarDay> days = new ArrayList<>();
        byDay.forEach((day, list) ->
            days.add(new CalendarDay(day, list.size(), list.stream().mapToInt(SessionSummary::getDurationSeconds).sum(), list.stream().map(SessionSummary::getId).toList()))
        );
        return new CalendarDto(period.wire(), basis.zone().getId(), range.from(), range.to(), days);
    }

    // --- Verlauf je Übung ---

    /**
     * Ein Training mit der Übung (FA-STAT-07): beste Werte je Art der Bestleistung (wie {@link WorkoutMetrics#candidates},
     * {@code heaviest_weight} über alle Wiederholungszahlen) und die Arten, in denen die Einheit eine neue Bestleistung
     * gebracht hat.
     */
    public record ProgressPoint(UUID sessionId, LocalDate date, Instant endedAt, String trackingType, Map<String, BigDecimal> values, List<String> records) {}

    /**
     * @param trackingTypes Erfassungsarten der Punkte, zuletzt genutzte zuerst (Kennzahl passend zur Erfassungsart)
     * @param markers Wechsel der Programmversion; kommen mit dem Programm (#106), bis dahin leer
     */
    public record ProgressDto(UUID exerciseId, String period, String zone, LocalDate from, LocalDate to, List<String> trackingTypes, List<ProgressPoint> points, List<Object> markers) {}

    @Transactional
    public ProgressDto progress(UUID ownerId, UUID exerciseId, StatisticsRules.Period period) {
        UUID id = exercises.referenceable(ownerId, exerciseId).orElseThrow(NotFoundException::new);
        WeeklyStatsService.Basis basis = weeklyStats.basis(ownerId);
        StatisticsRules.Range range = rangeOf(ownerId, period, basis);
        Map<UUID, List<WorkoutStore.ProgressRow>> bySession = new LinkedHashMap<>();
        for (WorkoutStore.ProgressRow row : store.progressOf(ownerId, id, start(range.from(), basis), start(range.to().plusDays(1), basis), MAX_SESSION)) {
            bySession.computeIfAbsent(row.sessionId(), key -> new ArrayList<>()).add(row);
        }
        List<ProgressPoint> points = new ArrayList<>();
        Set<String> types = new LinkedHashSet<>();
        for (List<WorkoutStore.ProgressRow> rows : bySession.values()) {
            WorkoutStore.ProgressRow first = rows.getFirst();
            // Eine Übung kann in einer Einheit unter zwei Erfassungsarten stehen; der Punkt folgt der ersten
            TrackingType type = WireValue.parse(TrackingType.class, first.trackingType());
            Map<WorkoutMetrics.RecordKind, BigDecimal> best = new TreeMap<>();
            for (WorkoutStore.ProgressRow row : rows) {
                if (!row.trackingType().equals(first.trackingType())) {
                    continue;
                }
                WorkoutMetrics.Set set = new WorkoutMetrics.Set(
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
                );
                for (WorkoutMetrics.Candidate candidate : WorkoutMetrics.candidates(type, set)) {
                    BigDecimal current = best.get(candidate.kind());
                    if (current == null || candidate.kind().better(candidate.value(), current)) {
                        best.put(candidate.kind(), candidate.value());
                    }
                }
            }
            Map<String, BigDecimal> values = new LinkedHashMap<>();
            best.forEach((kind, value) -> values.put(kind.wire(), value));
            Set<String> recordKinds = new LinkedHashSet<>();
            for (Map<String, Object> record : WorkoutCodec.jsonList(json, first.personalRecords())) {
                if (id.toString().equals(String.valueOf(record.get("exerciseId")))) {
                    recordKinds.add(String.valueOf(record.get("kind")));
                }
            }
            points.add(
                new ProgressPoint(first.sessionId(), first.endedAt().atZone(basis.zone()).toLocalDate(), first.endedAt(), first.trackingType(), values, List.copyOf(recordKinds))
            );
        }
        for (int i = points.size() - 1; i >= 0; i--) {
            types.add(points.get(i).trackingType());
        }
        return new ProgressDto(id, period.wire(), basis.zone().getId(), range.from(), range.to(), List.copyOf(types), points, List.of());
    }

    // --- Bestleistungen ---

    /** Aktuelle Bestleistung (FA-STAT-11) mit Hauptmuskelgruppe der Übung und Datum in der Zeitzone der Person. */
    public record RecordDto(
        UUID exerciseId,
        String muscleGroup,
        String trackingType,
        String kind,
        Integer reps,
        BigDecimal value,
        String unit,
        UUID sessionId,
        Instant achievedAt,
        LocalDate date
    ) {}

    /** @param muscleGroup Hauptmuskelgruppe im Wire-Format; leer für alle */
    @Transactional(readOnly = true)
    public List<RecordDto> records(UUID ownerId, String muscleGroup) {
        if (muscleGroup != null) {
            try {
                WireValue.parse(MuscleGroup.class, muscleGroup);
            } catch (IllegalArgumentException e) {
                throw WorkoutErrors.invalid();
            }
        }
        WeeklyStatsService.Basis basis = weeklyStats.basis(ownerId);
        List<PersonalRecord> all = records.findAllByOwnerIdOrderByExerciseIdAscKindAscRepsAsc(ownerId);
        Set<UUID> ids = new HashSet<>();
        all.forEach(record -> ids.add(record.getExerciseId()));
        Map<UUID, String> groups = exercises.mainMuscleGroups(ownerId, ids);
        List<RecordDto> result = new ArrayList<>();
        for (PersonalRecord record : all) {
            String group = groups.get(record.getExerciseId());
            if (muscleGroup != null && !muscleGroup.equals(group)) {
                continue;
            }
            result.add(
                new RecordDto(
                    record.getExerciseId(),
                    group,
                    record.getTrackingType(),
                    record.getKind(),
                    record.getReps() == 0 ? null : record.getReps(),
                    record.getValue(),
                    record.getUnit(),
                    record.getSessionId(),
                    record.getAchievedAt(),
                    record.getAchievedAt().atZone(basis.zone()).toLocalDate()
                )
            );
        }
        return result;
    }

    // --- Ernährung ---

    /**
     * Kalorien, Makronährstoffe und Wasser je Tag gegen das damals gültige Ziel (FA-STAT-12, Kann, #93); nur Tage mit
     * Daten. {@code goals} sind die aktuellen Ziele.
     */
    public record NutritionDto(String period, String zone, LocalDate from, LocalDate to, NutritionStatistics.Goals goals, List<NutritionStatistics.Day> days) {}

    @Transactional
    public NutritionDto nutrition(UUID ownerId, StatisticsRules.Period period) {
        WeeklyStatsService.Basis basis = weeklyStats.basis(ownerId);
        StatisticsRules.Range range = rangeOf(ownerId, period, basis);
        return new NutritionDto(period.wire(), basis.zone().getId(), range.from(), range.to(), nutrition.currentGoals(ownerId), nutrition.days(ownerId, range.from(), range.to()));
    }

    private StatisticsRules.Range rangeOf(UUID ownerId, StatisticsRules.Period period, WeeklyStatsService.Basis basis) {
        List<app.gymprint.workout.domain.WeeklyStat> all = weeklyStats.current(ownerId, basis);
        LocalDate today = clock.instant().atZone(basis.zone()).toLocalDate();
        return StatisticsRules.range(period, today, basis.weekStartDay(), all.isEmpty() ? null : all.getFirst().getWeekStart());
    }

    private static Instant start(LocalDate day, WeeklyStatsService.Basis basis) {
        return day.atStartOfDay(basis.zone()).toInstant();
    }
}
