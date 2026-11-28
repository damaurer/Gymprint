package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.ReferenceKind;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.program.service.TodayWorkoutService;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code adapt_today_workout} (#106, docs/07 7.1 „Ich habe heute nur 30 Minuten“): Das Modell liefert nur das
 * Zeitbudget; die Kürzung rechnet {@link TodayWorkoutService} deterministisch aus dem fälligen Tag. Ergebnis ist eine
 * Variante nur für heute; Plan und Programm bleiben unverändert. Ausgang {@code created} (Chip „Kurzes Training für
 * heute erstellt“ mit {@code planId}, öffnet die Variante) oder {@code nothing}.
 */
@Component
@Order(95)
class AdaptTodayWorkoutTool implements CoachTool {

    private static final String SCHEMA = ToolSchema.object()
        .integer("minutes", "Time the user has today in minutes.", TodayWorkoutService.MIN_MINUTES, TodayWorkoutService.MAX_MINUTES)
        .required("minutes")
        .toJson();

    private final TodayWorkoutService todays;
    private final ExerciseRefs refs;

    AdaptTodayWorkoutTool(TodayWorkoutService todays, ExerciseRefs refs) {
        this.todays = todays;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "adapt_today_workout";
    }

    @Override
    public String description() {
        return (
            "Creates a shorter version of today's workout (the next due program day, or the suggested plan without a program) for the given time budget. " +
            "Only for today: the plan and the program stay unchanged. The server decides what to cut; describe the result, do not change it."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        int minutes = request.arguments().integer("minutes", 30, TodayWorkoutService.MIN_MINUTES, TodayWorkoutService.MAX_MINUTES);
        Optional<TodayWorkoutService.Result> adapted = todays.adapt(request.ownerId(), minutes);
        Map<String, Object> body = new LinkedHashMap<>();
        if (adapted.isEmpty()) {
            body.put("outcome", "nothing");
            body.put("hint", "There is no plan to shorten today. Suggest creating a plan or program.");
            return ToolResult.ok(body);
        }
        TodayWorkoutService.Result result = adapted.get();
        body.put("outcome", "created");
        body.put("planId", request.run().ref(ReferenceKind.PLAN, result.planId(), result.planName()));
        if (result.programDayId() != null) {
            body.put("dayId", request.run().ref(ReferenceKind.PROGRAM_DAY, result.programDayId(), result.dayLabel()));
            body.put("day", result.dayLabel());
        }
        body.put("budgetMinutes", result.budgetMinutes());
        body.put("originalMinutes", Math.round(result.originalSeconds() / 60.0));
        body.put("estimatedMinutes", Math.round(result.estimatedSeconds() / 60.0));
        body.put("droppedExercises", result.dropped());
        Map<java.util.UUID, ExerciseSummaryDto> known = refs.visible(result.exercises().stream().map(TodayWorkoutService.Item::exerciseId).toList(), request.ownerId());
        List<Map<String, Object>> items = new ArrayList<>();
        for (TodayWorkoutService.Item item : result.exercises()) {
            ExerciseSummaryDto summary = known.get(item.exerciseId());
            Map<String, Object> entry = new LinkedHashMap<>();
            entry.put("exercise", summary == null ? null : ExerciseRefs.name(summary, request.language()));
            entry.put("sets", item.sets());
            if (item.restSeconds() != null) {
                entry.put("restSeconds", item.restSeconds());
            }
            items.add(entry);
        }
        body.put("exercises", items);
        return ToolResult.ok(body);
    }
}
