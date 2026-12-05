package app.gymprint.ai.tool;

import app.gymprint.nutrition.service.NutritionStatistics;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_nutrition_summary} (#93): Summen je Tag der letzten Tage (Standard 7, höchstens 30) gegen die Ziele und
 * der Durchschnitt der Tage mit Einträgen. Keine einzelnen Lebensmittel.
 */
@Component
@Order(60)
class GetNutritionSummaryTool implements CoachTool {

    static final int DEFAULT_DAYS = 7;
    static final int MAX_DAYS = 30;

    private static final String SCHEMA = ToolSchema.object().integer("days", "Number of most recent days including today (default 7, at most 30).", 1, MAX_DAYS).toJson();

    private final NutritionStatistics statistics;

    GetNutritionSummaryTool(NutritionStatistics statistics) {
        this.statistics = statistics;
    }

    @Override
    public String name() {
        return "get_nutrition_summary";
    }

    @Override
    public String description() {
        return "Summarises the user's nutrition of the last days: calories, protein, carbs, fat and water per day against the goals, plus averages.";
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        int count = request.arguments().integer("days", DEFAULT_DAYS, 1, MAX_DAYS);
        LocalDate today = request.run().today();
        List<NutritionStatistics.Day> found = statistics.days(request.ownerId(), today.minusDays(count - 1L), today);
        List<Map<String, Object>> list = new ArrayList<>();
        int logged = 0;
        double kcal = 0;
        double protein = 0;
        double carbs = 0;
        double fat = 0;
        for (NutritionStatistics.Day day : found) {
            if (day.entries() == 0 && day.waterMl() == 0) {
                continue;
            }
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("when", request.run().relativeDate(day.date()));
            item.put("kcal", day.kcal());
            item.put("proteinG", Math.round(day.proteinG()));
            item.put("carbsG", Math.round(day.carbsG()));
            item.put("fatG", Math.round(day.fatG()));
            item.put("waterMl", day.waterMl());
            item.put("entries", day.entries());
            if (day.goals() != null) {
                item.put("goalKcal", day.goals().kcal());
            }
            list.add(item);
            if (day.entries() > 0) {
                logged++;
                kcal += day.kcal();
                protein += day.proteinG();
                carbs += day.carbsG();
                fat += day.fatG();
            }
        }
        NutritionStatistics.Goals goals = statistics.currentGoals(request.ownerId());
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("days", count);
        result.put("daysWithEntries", logged);
        result.put("goals", goals);
        if (logged > 0) {
            Map<String, Object> average = new LinkedHashMap<>();
            average.put("kcal", Math.round(kcal / logged));
            average.put("proteinG", Math.round(protein / logged));
            average.put("carbsG", Math.round(carbs / logged));
            average.put("fatG", Math.round(fat / logged));
            result.put("averagePerLoggedDay", average);
        }
        result.put("perDay", list);
        if (list.isEmpty()) {
            result.put("hint", "The user has not logged any nutrition in this period. Do not invent any.");
        }
        return ToolResult.ok(result);
    }
}
