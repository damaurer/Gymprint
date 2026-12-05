package app.gymprint.ai.tool;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.workout.service.StatisticsRules;
import app.gymprint.workout.service.StatisticsService;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_statistics} (#77, FA-STAT-15): Kennzahlen eines Zeitraums mit Vorperiode, Wochenreihe und Muskelgruppen,
 * oder mit {@code exercise} der Verlauf einer Übung (beste Werte je Training, Bestleistungen). Nur Kennzahlen und
 * Verläufe, keine Rohdaten; lange Verläufe werden gleichmäßig ausgedünnt.
 */
@Component
@Order(80)
class GetStatisticsTool implements CoachTool {

    /** Höchstzahl Punkte eines Übungsverlaufs bzw. Wochen der Reihe. */
    static final int MAX_POINTS = 26;

    private static final List<String> PERIODS = Arrays.stream(StatisticsRules.Period.values()).map(StatisticsRules.Period::wire).toList();
    private static final List<String> METRICS = List.of("sessions", "duration", "sets", "volume", "distance", "records", "estimated_max", "heaviest_weight", "most_reps");

    private static final String SCHEMA = ToolSchema.object()
        .enumeration("period", "Period: 4w (default), 3m, 6m, 1y or all.", PERIODS)
        .string("exercise", "Optional: exercise id from get_exercise_library (or its name) for the progress of one exercise.")
        .enumeration("metric", "Optional: the figure of interest.", METRICS)
        .toJson();

    private final StatisticsService statistics;
    private final ExerciseRefs refs;

    GetStatisticsTool(StatisticsService statistics, ExerciseRefs refs) {
        this.statistics = statistics;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "get_statistics";
    }

    @Override
    public String description() {
        return (
            "Returns the user's training statistics for a period: totals compared with the previous period, weekly series and sets per muscle group. " +
            "With exercise it returns the progress of that exercise (best values per workout and personal records). Use it for questions about progress."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        ToolArguments args = request.arguments();
        String wire = args.text("period", 10).orElse(StatisticsRules.Period.WEEKS_4.wire()).toLowerCase(java.util.Locale.ROOT);
        StatisticsRules.Period period = StatisticsRules.Period.parse(wire).orElseThrow(() -> new ToolArgumentException("period has an unknown value"));
        String metric = args.text("metric", 30).orElse(null);
        if (metric != null && !METRICS.contains(metric)) {
            throw new ToolArgumentException("metric has an unknown value");
        }
        Optional<String> exercise = args.text("exercise", 120);
        if (exercise.isPresent()) {
            Optional<UUID> id = refs.resolve(exercise.get(), request.ownerId());
            if (id.isEmpty() && !looksLikeId(exercise.get())) {
                id = refs.byName(exercise.get(), request.ownerId(), request.language()).map(ExerciseSummaryDto::id);
            }
            if (id.isEmpty()) {
                return ToolResult.error("unknown_reference", "Unknown exercise. Use get_exercise_library to find its id.");
            }
            return progress(request, id.get(), period, metric);
        }
        return summary(request, period, metric);
    }

    private ToolResult summary(ToolRequest request, StatisticsRules.Period period, String metric) {
        StatisticsService.SummaryDto summary = statistics.summary(request.ownerId(), period);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("period", summary.period());
        result.put("weeks", summary.range().weeks());
        result.put("totals", totals(summary.kpis()));
        if (summary.previousKpis() != null) {
            result.put("previousPeriod", totals(summary.previousKpis()));
        }
        result.put("currentStreakWeeks", summary.streak().weeks());
        result.put("weeklyTarget", summary.weeklyTarget());
        List<Map<String, Object>> weeks = new ArrayList<>();
        for (StatisticsRules.SeriesWeek week : thin(summary.weeks())) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("week", request.run().week(week.weekStart()));
            item.put("sessions", week.sessionCount());
            if (metric == null || List.of("sets", "volume").contains(metric)) {
                item.put("sets", week.setCount());
                item.put("volumeKg", plain(week.volumeKg()));
            }
            if ("duration".equals(metric)) {
                item.put("durationMinutes", Math.round(week.durationSeconds() / 60.0));
            }
            if ("distance".equals(metric)) {
                item.put("distanceM", plain(week.distanceMeters()));
            }
            if ("records".equals(metric)) {
                item.put("personalRecords", week.personalRecordCount());
            }
            weeks.add(item);
        }
        result.put("weeklySeries", weeks);
        result.put(
            "muscleGroups",
            summary.muscles().stream().map(share -> {
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("group", share.group());
                item.put("sets", share.sets());
                if (share.neglected()) {
                    item.put("neglected", true);
                }
                return item;
            }).toList()
        );
        if (summary.kpis().sessionCount() == 0) {
            result.put("hint", "No workouts in this period. Do not invent any.");
        }
        return ToolResult.ok(result);
    }

    private ToolResult progress(ToolRequest request, UUID exerciseId, StatisticsRules.Period period, String metric) {
        StatisticsService.ProgressDto progress = statistics.progress(request.ownerId(), exerciseId, period);
        ExerciseSummaryDto exercise = refs.visible(List.of(progress.exerciseId()), request.ownerId()).get(progress.exerciseId());
        Map<String, Object> result = new LinkedHashMap<>();
        if (exercise != null) {
            result.put("exercise", ExerciseRefs.name(exercise, request.language()));
            result.put("id", refs.id(exercise, request.run()));
        }
        result.put("period", progress.period());
        result.put("workouts", progress.points().size());
        List<Map<String, Object>> points = new ArrayList<>();
        for (StatisticsService.ProgressPoint point : thin(progress.points())) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("when", request.run().relativeDate(point.date()));
            Map<String, Object> values = new LinkedHashMap<>();
            point.values().forEach((kind, value) -> {
                if (metric == null || !METRICS.subList(6, METRICS.size()).contains(metric) || metric.equals(kind)) {
                    values.put(kind, plain(value));
                }
            });
            item.put("best", values);
            if (!point.records().isEmpty()) {
                item.put("newRecords", point.records());
            }
            points.add(item);
        }
        result.put("progress", points);
        List<Map<String, Object>> records = new ArrayList<>();
        for (StatisticsService.RecordDto record : statistics.records(request.ownerId(), null)) {
            if (!record.exerciseId().equals(progress.exerciseId())) {
                continue;
            }
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("kind", record.kind());
            if (record.reps() != null) {
                item.put("reps", record.reps());
            }
            item.put("value", plain(record.value()));
            item.put("unit", record.unit());
            if (record.date() != null) {
                item.put("when", request.run().relativeDate(record.date()));
            }
            records.add(item);
        }
        result.put("personalRecords", records);
        if (progress.points().isEmpty()) {
            result.put("hint", "No workouts with this exercise in this period. Do not invent any.");
        }
        return ToolResult.ok(result);
    }

    private static Map<String, Object> totals(StatisticsRules.Kpis kpis) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("sessions", kpis.sessionCount());
        item.put("durationMinutes", Math.round(kpis.durationSeconds() / 60.0));
        item.put("sets", kpis.setCount());
        item.put("volumeKg", plain(kpis.volumeKg()));
        if (kpis.distanceMeters() != null && kpis.distanceMeters().signum() > 0) {
            item.put("distanceM", plain(kpis.distanceMeters()));
        }
        item.put("personalRecords", kpis.personalRecordCount());
        if (kpis.adherencePercent() != null) {
            item.put("adherencePercent", kpis.adherencePercent());
        }
        return item;
    }

    /** Höchstens {@link #MAX_POINTS} Einträge, gleichmäßig verteilt, der letzte immer dabei. */
    static <T> List<T> thin(List<T> items) {
        if (items.size() <= MAX_POINTS) {
            return items;
        }
        List<T> result = new ArrayList<>();
        double step = (items.size() - 1) / (double) (MAX_POINTS - 1);
        for (int i = 0; i < MAX_POINTS; i++) {
            result.add(items.get((int) Math.round(i * step)));
        }
        return result;
    }

    private static boolean looksLikeId(String value) {
        try {
            UUID.fromString(value.strip());
            return true;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private static String plain(BigDecimal value) {
        return value == null ? "0" : value.stripTrailingZeros().toPlainString();
    }
}
